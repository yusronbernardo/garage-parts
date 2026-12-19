"""Garage Matching Engine — matches car owners' repair requests to the best workshops."""

from __future__ import annotations

import math
import sqlite3
import statistics
from typing import Any

from app.engine.anti_gaming import (
    assess_garage_integrity,
    bayesian_rating,
    haversine_km,
)

DEFAULT_MATCH_WEIGHTS: dict[str, float] = {
    "distance": 0.22,
    "price": 0.16,
    "specialty": 0.20,
    "availability": 0.10,
    "rating": 0.16,
    "response_speed": 0.16,
}


def _normalize_weights(custom: dict[str, float] | None) -> dict[str, float]:
    merged = dict(DEFAULT_MATCH_WEIGHTS)
    if custom:
        for key in DEFAULT_MATCH_WEIGHTS:
            if key in custom and custom[key] >= 0:
                merged[key] = float(custom[key])
    total = sum(merged.values())
    if total <= 0:
        return dict(DEFAULT_MATCH_WEIGHTS)
    return {k: v / total for k, v in merged.items()}


def match_garages(
    conn: sqlite3.Connection,
    *,
    car_make: str,
    car_model: str,
    service_type: str,
    lat: float,
    lng: float,
    max_budget_qar: float = 350.0,
    weights: dict[str, float] | None = None,
    enable_anti_gaming: bool = True,
    top_k: int = 10,
) -> dict[str, Any]:
    """Rank garages for a repair request with full score breakdown & founder explanation."""
    w = _normalize_weights(weights)
    rows = conn.execute("SELECT * FROM garages").fetchall()
    if not rows:
        return {"weights_used": w, "results": []}

    clean_labors = [
        float(r["base_labor_qar"]) for r in rows if not int(r["is_spam_flagged"])
    ]
    median_labor = statistics.median(clean_labors) if clean_labors else 250.0
    target_make = car_make.strip().lower()

    scored: list[dict[str, Any]] = []
    for row in rows:
        distance_km = haversine_km(lat, lng, float(row["lat"]), float(row["lng"]))
        distance_score = math.exp(-distance_km / 10.0)

        labor = float(row["base_labor_qar"])
        if labor <= max_budget_qar:
            # Reward competitive fair pricing without rewarding unrealistically cheap outliers
            ratio = labor / max(1.0, max_budget_qar)
            price_score = max(0.35, min(1.0, 1.15 - 0.55 * ratio))
        else:
            over_ratio = (labor - max_budget_qar) / max(1.0, max_budget_qar)
            price_score = max(0.05, 0.55 - over_ratio)

        specialties = [
            s.strip().lower()
            for s in str(row["specialties_csv"]).split(",")
            if s.strip()
        ]
        if target_make in specialties:
            specialty_score = 1.0
            specialty_label = "exact"
        elif any(m in specialties for m in ("toyota", "nissan", "honda", "lexus")):
            specialty_score = 0.6
            specialty_label = "partial"
        else:
            specialty_score = 0.3
            specialty_label = "generalist"

        availability_score = min(
            1.0, max(0.0, int(row["available_slots"]) / max(1, int(row["max_slots"])))
        )

        smoothed_rating = bayesian_rating(
            float(row["rating_avg"]), int(row["rating_count"])
        )
        rating_score = min(1.0, max(0.0, (smoothed_rating - 2.5) / 2.5))

        response_min = float(row["avg_response_min"])
        response_speed_score = math.exp(-max(0.0, response_min - 2.0) / 10.0)

        breakdown = {
            "distance": round(distance_score, 3),
            "price": round(price_score, 3),
            "specialty": round(specialty_score, 3),
            "availability": round(availability_score, 3),
            "rating": round(rating_score, 3),
            "response_speed": round(response_speed_score, 3),
        }

        raw_score = sum(w[k] * breakdown[k] for k in w)

        integrity = assess_garage_integrity(
            base_labor_qar=labor,
            market_median_labor_qar=median_labor,
            completion_rate=float(row["completion_rate"]),
            ghost_rate=float(row["ghost_rate"]),
            rating_count=int(row["rating_count"]),
            verified_newcomer=bool(row["verified_newcomer"]),
            is_spam_flagged=bool(row["is_spam_flagged"]),
            enable_anti_gaming=enable_anti_gaming,
        )

        final_score = round(
            max(0.0, min(1.0, raw_score + integrity.boost - integrity.penalty)), 4
        )

        reasons: list[str] = []
        if specialty_label == "exact":
            reasons.append(f"{car_make} specialist")
        else:
            reasons.append("general GCC workshop")
        reasons.append(f"{distance_km:.1f} km away")
        reasons.append(f"replies in ~{response_min:.1f}m on WhatsApp")
        reasons.append(f"est. {labor:.0f} QAR")
        if integrity.flags:
            reasons.append("flags: " + ", ".join(integrity.flags))

        scored.append(
            {
                "garage_id": row["id"],
                "name": row["name"],
                "zone": row["zone"],
                "plan_tier": row["plan_tier"],
                "distance_km": distance_km,
                "estimated_labor_qar": labor,
                "rating_raw": float(row["rating_avg"]),
                "rating_count": int(row["rating_count"]),
                "rating_bayesian": smoothed_rating,
                "avg_response_min": response_min,
                "completion_rate": float(row["completion_rate"]),
                "ghost_rate": float(row["ghost_rate"]),
                "available_slots": int(row["available_slots"]),
                "specialty_match": specialty_label,
                "raw_score": round(raw_score, 4),
                "boost": integrity.boost,
                "penalty": integrity.penalty,
                "final_score": final_score,
                "score_breakdown": breakdown,
                "flags": integrity.flags,
                "integrity_notes": integrity.notes,
                "explanation": f"{row['name']} ({row['zone']}): " + " · ".join(reasons) + ".",
            }
        )

    scored.sort(key=lambda item: (-item["final_score"], item["distance_km"]))
    for idx, item in enumerate(scored, start=1):
        item["rank"] = idx

    return {
        "request": {
            "car_make": car_make,
            "car_model": car_model,
            "service_type": service_type,
            "max_budget_qar": max_budget_qar,
            "enable_anti_gaming": enable_anti_gaming,
        },
        "market_median_labor_qar": round(median_labor, 2),
        "weights_used": {k: round(v, 3) for k, v in w.items()},
        "results": scored[:top_k],
    }
