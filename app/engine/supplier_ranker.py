"""Supplier & Scrap Quote Ranker — ranks OEM, aftermarket, and scrap quotes with anti-gaming."""

from __future__ import annotations

import math
import sqlite3
from typing import Any

from app.engine.anti_gaming import assess_quote_integrity

QUOTE_WEIGHTS: dict[str, float] = {
    "price": 0.28,
    "delivery": 0.20,
    "condition": 0.18,
    "warranty": 0.14,
    "reliability": 0.20,
}

CONDITION_BASE_SCORE: dict[str, float] = {
    "oem": 1.0,
    "aftermarket": 0.78,
    "scrap": 0.58,
}


def rank_supplier_quotes(
    conn: sqlite3.Connection,
    *,
    rfq_id: str,
    preferred_condition: str = "any",
    enable_anti_gaming: bool = True,
) -> dict[str, Any]:
    """Rank all quotes submitted for an RFQ with lowball & duplicate-spam protection."""
    rows = conn.execute(
        """
        SELECT
            sq.*,
            p.name AS part_name,
            p.median_price_qar,
            p.vehicle_make,
            p.vehicle_model,
            s.name AS supplier_name,
            s.supplier_type,
            s.zone AS supplier_zone,
            s.reliability_score,
            s.fulfillment_rate,
            s.spam_strikes
        FROM supplier_quotes sq
        JOIN parts_catalog p ON p.sku = sq.part_sku
        JOIN suppliers s ON s.id = sq.supplier_id
        WHERE sq.rfq_id = ?
        """,
        (rfq_id,),
    ).fetchall()

    if not rows:
        raise ValueError(f"No supplier quotes found for RFQ: {rfq_id}")

    median_price = float(rows[0]["median_price_qar"])
    pref = preferred_condition.strip().lower()

    # Detect runtime duplicate listings from the same supplier in this RFQ
    supplier_counts: dict[str, int] = {}
    for row in rows:
        sid = str(row["supplier_id"])
        supplier_counts[sid] = supplier_counts.get(sid, 0) + 1

    ranked: list[dict[str, Any]] = []
    seen_supplier: set[str] = set()

    for row in rows:
        sid = str(row["supplier_id"])
        is_dup = bool(row["is_duplicate_listing"]) or (sid in seen_supplier)
        seen_supplier.add(sid)

        price = float(row["price_qar"])
        price_ratio = price / max(1.0, median_price)
        # Fair competitive pricing near or moderately below median scores highest
        if price_ratio <= 1.0:
            price_score = min(1.0, 0.72 + (1.0 - price_ratio) * 0.65)
        else:
            price_score = max(0.10, 0.72 - (price_ratio - 1.0) * 1.1)

        delivery_hours = float(row["delivery_hours"])
        delivery_score = math.exp(-max(0.0, delivery_hours - 1.0) / 5.0)

        cond = str(row["condition"]).lower()
        if pref in ("oem", "aftermarket", "scrap"):
            condition_score = 1.0 if cond == pref else CONDITION_BASE_SCORE.get(cond, 0.5) * 0.72
        else:
            condition_score = CONDITION_BASE_SCORE.get(cond, 0.6)

        warranty_months = int(row["warranty_months"])
        warranty_score = min(1.0, warranty_months / 12.0)

        reliability_score = float(row["reliability_score"])

        breakdown = {
            "price": round(price_score, 3),
            "delivery": round(delivery_score, 3),
            "condition": round(condition_score, 3),
            "warranty": round(warranty_score, 3),
            "reliability": round(reliability_score, 3),
        }

        raw_score = sum(QUOTE_WEIGHTS[k] * breakdown[k] for k in QUOTE_WEIGHTS)
        integrity = assess_quote_integrity(
            price_qar=price,
            market_median_qar=median_price,
            is_duplicate_listing=is_dup,
            supplier_spam_strikes=int(row["spam_strikes"]),
            supplier_reliability=reliability_score,
            enable_anti_gaming=enable_anti_gaming,
        )

        final_score = round(max(0.0, min(1.0, raw_score - integrity.penalty)), 4)

        summary_bits = [
            f"{price:.0f} QAR ({cond.upper()})",
            f"{delivery_hours:.1f}h delivery",
            f"{warranty_months}m warranty",
            f"{reliability_score * 100:.0f}% seller trust",
        ]
        if integrity.flags:
            summary_bits.append("PENALIZED: " + ", ".join(integrity.flags))

        ranked.append(
            {
                "quote_id": row["id"],
                "supplier_id": sid,
                "supplier_name": row["supplier_name"],
                "supplier_type": row["supplier_type"],
                "supplier_zone": row["supplier_zone"],
                "price_qar": price,
                "price_vs_median_pct": round(price_ratio * 100, 1),
                "delivery_hours": delivery_hours,
                "condition": cond,
                "warranty_months": warranty_months,
                "reliability_score": reliability_score,
                "raw_score": round(raw_score, 4),
                "penalty": integrity.penalty,
                "final_score": final_score,
                "score_breakdown": breakdown,
                "flags": integrity.flags,
                "integrity_notes": integrity.notes,
                "explanation": f"{row['supplier_name']}: " + " · ".join(summary_bits) + ".",
            }
        )

    ranked.sort(key=lambda item: (-item["final_score"], item["price_qar"]))
    for idx, item in enumerate(ranked, start=1):
        item["rank"] = idx

    return {
        "rfq_id": rfq_id,
        "part_sku": rows[0]["part_sku"],
        "part_name": rows[0]["part_name"],
        "vehicle": f"{rows[0]['vehicle_make']} {rows[0]['vehicle_model']}",
        "market_median_qar": median_price,
        "preferred_condition": pref,
        "enable_anti_gaming": enable_anti_gaming,
        "quotes": ranked,
    }
