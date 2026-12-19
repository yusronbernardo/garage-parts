"""Offline A/B Experiment Simulator — Rule-Based v1 vs ML-Assisted Logistic Scorer v2."""

from __future__ import annotations

import math
import random
import sqlite3
from typing import Any

FEATURE_NAMES = [
    "distance_norm",
    "price_fit",
    "specialty_match",
    "rating_norm",
    "response_speed_norm",
    "completion_rate",
    "gaming_flag",
]


def _extract_features(row: sqlite3.Row) -> list[float]:
    dist_norm = math.exp(-float(row["distance_km"]) / 10.0)
    price_fit = max(0.0, 1.0 - abs(float(row["price_ratio"]) - 0.95))
    specialty = float(row["specialty_match"])
    rating_norm = max(0.0, min(1.0, (float(row["rating_bayesian"]) - 2.5) / 2.5))
    speed_norm = math.exp(-max(0.0, float(row["response_min"]) - 2.0) / 10.0)
    completion = float(row["completion_rate"])
    gaming = float(row["is_gaming_suspect"])
    return [
        dist_norm,
        price_fit,
        specialty,
        rating_norm,
        speed_norm,
        completion,
        gaming,
    ]


def _rule_based_v1_score(features: list[float]) -> float:
    """Variant A (v1): Simple day-1 rule weights (heavier on distance & rating, lighter on completion/anti-gaming)."""
    dist_norm, price_fit, specialty, rating_norm, speed_norm, completion, gaming = features
    raw = (
        0.30 * dist_norm
        + 0.22 * price_fit
        + 0.14 * specialty
        + 0.22 * rating_norm
        + 0.08 * speed_norm
        + 0.04 * completion
    )
    # Naive v1 has only a mild penalty for gaming
    return max(0.0, raw - 0.10 * gaming)


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def _fit_logistic_scorer(
    train_x: list[list[float]],
    train_y: list[int],
    *,
    lr: float = 0.25,
    l2: float = 0.015,
    epochs: int = 350,
) -> tuple[list[float], float]:
    """Pure-Python L2-regularized Logistic Regression trained via batch gradient descent."""
    n_samples = len(train_x)
    n_features = len(FEATURE_NAMES)
    weights = [0.0] * n_features
    bias = 0.0

    for _ in range(epochs):
        grad_w = [0.0] * n_features
        grad_b = 0.0
        for x, y in zip(train_x, train_y):
            z = bias + sum(w * xi for w, xi in zip(weights, x))
            pred = _sigmoid(z)
            err = pred - y
            grad_b += err
            for j in range(n_features):
                grad_w[j] += err * x[j]

        bias -= lr * (grad_b / n_samples)
        for j in range(n_features):
            weights[j] -= lr * ((grad_w[j] / n_samples) + l2 * weights[j])

    return weights, bias


def _predict_ml_v2_score(
    features: list[float], weights: list[float], bias: float
) -> float:
    z = bias + sum(w * xi for w, xi in zip(weights, features))
    base_prob = _sigmoid(z)
    # Enforce hard anti-gaming guardrail on top of ML probability
    gaming = features[6]
    return max(0.0, base_prob - 0.25 * gaming)


def run_ab_experiment(
    conn: sqlite3.Connection,
    *,
    group_size: int = 4,
    seed: int = 42,
) -> dict[str, Any]:
    """Train ML v2 on 70% historical data and run an A/B slate replay on the 30% holdout set."""
    rows = conn.execute("SELECT * FROM historical_outcomes ORDER BY id ASC").fetchall()
    if len(rows) < 20:
        raise ValueError("Not enough historical outcomes to run an A/B experiment.")

    split_idx = int(len(rows) * 0.70)
    train_rows = rows[:split_idx]
    test_rows = list(rows[split_idx:])

    train_x = [_extract_features(r) for r in train_rows]
    train_y = [int(r["converted"]) for r in train_rows]
    weights, bias = _fit_logistic_scorer(train_x, train_y)

    # Group holdout candidates into simulated customer request slates of size `group_size`
    rng = random.Random(seed)
    rng.shuffle(test_rows)

    slates: list[list[sqlite3.Row]] = []
    for i in range(0, len(test_rows) - group_size + 1, group_size):
        slates.append(test_rows[i : i + group_size])

    def evaluate_variant(mode: str) -> dict[str, Any]:
        top1_conversions = 0
        total_response_min = 0.0
        total_completion = 0.0
        gaming_picked = 0
        distinct_winners: set[str] = set()

        for slate in slates:
            scored = []
            for candidate in slate:
                feats = _extract_features(candidate)
                score = (
                    _rule_based_v1_score(feats)
                    if mode == "v1"
                    else _predict_ml_v2_score(feats, weights, bias)
                )
                scored.append((score, candidate))
            scored.sort(key=lambda pair: -pair[0])
            winner = scored[0][1]

            top1_conversions += int(winner["converted"])
            total_response_min += float(winner["response_min"])
            total_completion += float(winner["completion_rate"])
            gaming_picked += int(winner["is_gaming_suspect"])
            distinct_winners.add(str(winner["garage_id"]))

        n = max(1, len(slates))
        return {
            "slates_evaluated": n,
            "top1_conversion_rate_pct": round((top1_conversions / n) * 100.0, 1),
            "avg_winner_response_min": round(total_response_min / n, 2),
            "avg_winner_completion_pct": round((total_completion / n) * 100.0, 1),
            "gaming_suppression_rate_pct": round((1.0 - (gaming_picked / n)) * 100.0, 1),
            "distinct_garages_winning": len(distinct_winners),
        }

    metrics_v1 = evaluate_variant("v1")
    metrics_v2 = evaluate_variant("v2")

    conv_lift = round(
        metrics_v2["top1_conversion_rate_pct"] - metrics_v1["top1_conversion_rate_pct"],
        1,
    )
    resp_delta = round(
        metrics_v1["avg_winner_response_min"] - metrics_v2["avg_winner_response_min"],
        2,
    )

    learned_weights = {
        name: round(w, 3) for name, w in zip(FEATURE_NAMES, weights)
    }

    return {
        "train_samples": len(train_rows),
        "holdout_samples": len(test_rows),
        "slates_compared": len(slates),
        "variant_a_rule_based_v1": metrics_v1,
        "variant_b_ml_assisted_v2": metrics_v2,
        "deltas": {
            "conversion_lift_pp": conv_lift,
            "response_time_saved_min": resp_delta,
            "gaming_suppression_gain_pp": round(
                metrics_v2["gaming_suppression_rate_pct"]
                - metrics_v1["gaming_suppression_rate_pct"],
                1,
            ),
        },
        "learned_v2_weights": learned_weights,
        "founder_summary": (
            f"On {len(slates)} held-out customer request slates, ML-Assisted v2 achieved "
            f"{metrics_v2['top1_conversion_rate_pct']}% conversion vs {metrics_v1['top1_conversion_rate_pct']}% "
            f"for Rule-Based v1 ({conv_lift:+.1f} pp lift), cut average WhatsApp response time by "
            f"{resp_delta:+.2f} min, and suppressed {metrics_v2['gaming_suppression_rate_pct']}% of gaming suspects."
        ),
    }
