"""Parts Priority Allocator — resolves multi-garage contention for scarce parts fairly & fast."""

from __future__ import annotations

import math
import sqlite3
from typing import Any

from app.engine.anti_gaming import (
    HIGH_GHOST_THRESHOLD,
    LOW_COMPLETION_THRESHOLD,
    haversine_km,
)

PLAN_TIER_SCORES: dict[str, float] = {
    "enterprise": 1.0,
    "pro": 0.78,
    "starter": 0.55,
}

PRIORITY_WEIGHTS: dict[str, float] = {
    "plan_tier": 0.22,
    "response_time": 0.26,
    "completion_rate": 0.26,
    "distance": 0.14,
    "stock_confidence": 0.12,
}


def allocate_part_priority(
    conn: sqlite3.Connection,
    *,
    part_sku: str,
    competing_garage_ids: list[str] | None = None,
    enable_anti_gaming: bool = True,
) -> dict[str, Any]:
    """Determine which competing garage gets first dibs on a scarce part, with timed hold windows."""
    part = conn.execute(
        "SELECT * FROM parts_catalog WHERE sku = ?", (part_sku,)
    ).fetchone()
    if part is None:
        raise ValueError(f"Unknown part SKU: {part_sku}")

    if competing_garage_ids:
        placeholders = ",".join("?" for _ in competing_garage_ids)
        rows = conn.execute(
            f"""
            SELECT g.*, COALESCE(pr.garage_response_min, g.avg_response_min) AS req_response_min
            FROM garages g
            LEFT JOIN part_requests pr
              ON pr.garage_id = g.id AND pr.part_sku = ?
            WHERE g.id IN ({placeholders})
            """,
            [part_sku, *competing_garage_ids],
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT g.*, pr.garage_response_min AS req_response_min
            FROM part_requests pr
            JOIN garages g ON g.id = pr.garage_id
            WHERE pr.part_sku = ?
            """,
            (part_sku,),
        ).fetchall()

    stock_confidence = float(part["stock_confidence"])
    low_stock_warning = stock_confidence < 0.40
    # When stock confidence is shaky, shorten hold timer so part allocation doesn't stall
    base_hold_minutes = 8 if low_stock_warning else 15

    queue: list[dict[str, Any]] = []
    for row in rows:
        plan_score = PLAN_TIER_SCORES.get(str(row["plan_tier"]), 0.55)
        resp_min = float(row["req_response_min"])
        # If stock confidence is low, response speed matters even more
        resp_decay = 6.0 if low_stock_warning else 9.0
        response_score = math.exp(-max(0.0, resp_min - 1.5) / resp_decay)

        completion_rate = float(row["completion_rate"])
        ghost_rate = float(row["ghost_rate"])
        distance_km = haversine_km(
            float(part["warehouse_lat"]),
            float(part["warehouse_lng"]),
            float(row["lat"]),
            float(row["lng"]),
        )
        distance_score = math.exp(-distance_km / 12.0)

        breakdown = {
            "plan_tier": round(plan_score, 3),
            "response_time": round(response_score, 3),
            "completion_rate": round(completion_rate, 3),
            "distance": round(distance_score, 3),
            "stock_confidence": round(stock_confidence, 3),
        }

        raw_score = sum(PRIORITY_WEIGHTS[k] * breakdown[k] for k in PRIORITY_WEIGHTS)
        penalty = 0.0
        flags: list[str] = []

        if enable_anti_gaming:
            if ghost_rate > HIGH_GHOST_THRESHOLD or completion_rate < LOW_COMPLETION_THRESHOLD:
                penalty += 0.30
                flags.append("UNRELIABLE_BUYER_DEMOTION")
            if int(row["is_spam_flagged"]) == 1:
                penalty += 0.25
                flags.append("SPAM_FLAGGED")

        if int(row["verified_newcomer"]) == 1 and completion_rate >= 0.85:
            # Fairness boost so reliable Starter newcomers are not permanently starved by Enterprise tiers
            fairness_boost = 0.05
            flags.append("FAIRNESS_NEWCOMER_BOOST")
        else:
            fairness_boost = 0.0

        final_score = round(max(0.0, min(1.0, raw_score + fairness_boost - penalty)), 4)

        queue.append(
            {
                "garage_id": row["id"],
                "name": row["name"],
                "zone": row["zone"],
                "plan_tier": row["plan_tier"],
                "response_min": resp_min,
                "completion_rate": completion_rate,
                "ghost_rate": ghost_rate,
                "distance_to_warehouse_km": distance_km,
                "raw_score": round(raw_score, 4),
                "penalty": round(penalty, 3),
                "fairness_boost": fairness_boost,
                "priority_score": final_score,
                "score_breakdown": breakdown,
                "flags": flags,
            }
        )

    queue.sort(key=lambda item: (-item["priority_score"], item["response_min"]))
    for idx, item in enumerate(queue, start=1):
        item["queue_position"] = idx
        item["hold_window_minutes"] = base_hold_minutes if idx == 1 else max(5, base_hold_minutes - 5)
        if idx == 1:
            item["allocation_status"] = "ALLOCATED_FIRST_DIBS"
            item["explanation"] = (
                f"Gets first hold ({item['hold_window_minutes']}m): {item['plan_tier']} tier, "
                f"{item['response_min']:.1f}m response, {item['completion_rate'] * 100:.0f}% completion, "
                f"{item['distance_to_warehouse_km']:.1f} km from warehouse."
            )
        else:
            suffix = (
                f" Demoted due to {', '.join(item['flags'])}."
                if item["flags"]
                else " Queued automatically if #1 does not confirm within hold timer."
            )
            item["allocation_status"] = f"STANDBY_QUEUE_{idx}"
            item["explanation"] = f"Position #{idx} (score {item['priority_score']:.3f}).{suffix}"

    return {
        "part": {
            "sku": part["sku"],
            "name": part["name"],
            "vehicle_make": part["vehicle_make"],
            "vehicle_model": part["vehicle_model"],
            "stock_qty": int(part["stock_qty"]),
            "stock_confidence": stock_confidence,
            "warehouse_zone": part["warehouse_zone"],
            "low_stock_confidence_warning": low_stock_warning,
        },
        "enable_anti_gaming": enable_anti_gaming,
        "allocation_policy": (
            f"Fast-track {base_hold_minutes}m hold window (low stock confidence — speed prioritized)."
            if low_stock_warning
            else f"Standard {base_hold_minutes}m hold window with automatic cascade to standby queue."
        ),
        "queue": queue,
    }
