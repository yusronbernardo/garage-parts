"""Demand Radar — SQL-driven spare-parts demand forecasting by Qatar/GCC zone & vehicle make."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any


def compute_demand_radar(
    conn: sqlite3.Connection,
    *,
    zone: str | None = None,
    make: str | None = None,
    horizon_days: int = 7,
    reference_time: datetime | None = None,
) -> dict[str, Any]:
    """Run analytical SQL over 30-day RFQ history & job cards to forecast upcoming part hotspots."""
    if reference_time is None:
        # Anchor to latest timestamp in rfq_history so deterministic seed always stays fresh
        latest_row = conn.execute(
            "SELECT MAX(created_at) AS latest_ts FROM rfq_history"
        ).fetchone()
        if latest_row and latest_row["latest_ts"]:
            reference_time = datetime.fromisoformat(str(latest_row["latest_ts"]))
        else:
            reference_time = datetime.now(timezone.utc)

    cutoff_7d = (reference_time - timedelta(days=7)).isoformat()
    cutoff_30d = (reference_time - timedelta(days=30)).isoformat()

    where_clauses: list[str] = []
    params: list[Any] = [cutoff_7d, cutoff_30d, cutoff_7d, cutoff_30d]

    if zone and zone.strip().lower() != "all":
        where_clauses.append("LOWER(r.zone) = LOWER(?)")
        params.append(zone.strip())
    if make and make.strip().lower() != "all":
        where_clauses.append("LOWER(p.vehicle_make) = LOWER(?)")
        params.append(make.strip())

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    sql = f"""
        WITH rfq_agg AS (
            SELECT
                part_sku,
                zone,
                SUM(CASE WHEN created_at >= ? THEN quantity ELSE 0 END) AS rfq_7d_qty,
                SUM(CASE WHEN created_at >= ? THEN quantity ELSE 0 END) AS rfq_30d_qty,
                COUNT(CASE WHEN created_at >= '{cutoff_7d}' THEN 1 END) AS rfq_7d_events
            FROM rfq_history
            GROUP BY part_sku, zone
        ),
        job_agg AS (
            SELECT
                part_sku,
                zone,
                SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS jobs_7d,
                SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS jobs_30d
            FROM job_cards
            WHERE status = 'completed'
            GROUP BY part_sku, zone
        )
        SELECT
            r.part_sku,
            p.name AS part_name,
            p.vehicle_make,
            p.vehicle_model,
            r.zone,
            p.stock_qty,
            p.stock_confidence,
            r.rfq_7d_qty,
            r.rfq_30d_qty,
            r.rfq_7d_events,
            COALESCE(j.jobs_7d, 0) AS jobs_7d,
            COALESCE(j.jobs_30d, 0) AS jobs_30d
        FROM rfq_agg r
        JOIN parts_catalog p ON p.sku = r.part_sku
        LEFT JOIN job_agg j ON j.part_sku = r.part_sku AND j.zone = r.zone
        {where_sql}
        ORDER BY r.rfq_7d_qty DESC, r.rfq_30d_qty DESC
    """

    rows = conn.execute(sql, params).fetchall()
    horizon_scale = max(1, horizon_days) / 7.0

    hotspots: list[dict[str, Any]] = []
    for row in rows:
        rfq_7d = int(row["rfq_7d_qty"])
        rfq_30d = int(row["rfq_30d_qty"])
        jobs_7d = int(row["jobs_7d"])
        stock_qty = int(row["stock_qty"])

        # Weekly baseline across the earlier 23-day period
        earlier_qty = max(0, rfq_30d - rfq_7d)
        baseline_weekly = max(1.0, (earlier_qty / 23.0) * 7.0)
        velocity_ratio = round(rfq_7d / baseline_weekly, 2)

        # Blend recent 7-day demand (65%) + job-card signal (35%) scaled to horizon
        weighted_weekly = (0.65 * rfq_7d) + (0.35 * max(rfq_7d, jobs_7d * 1.4))
        trend_multiplier = min(1.45, max(0.85, 0.90 + 0.15 * velocity_ratio))
        predicted_units = max(1, round(weighted_weekly * trend_multiplier * horizon_scale))
        shortage_gap = max(0, predicted_units - stock_qty)

        if shortage_gap >= 8 or (velocity_ratio >= 2.5 and stock_qty <= 3):
            urgency = "CRITICAL"
        elif shortage_gap >= 3 or velocity_ratio >= 1.6:
            urgency = "HIGH"
        else:
            urgency = "NORMAL"

        hotspots.append(
            {
                "part_sku": row["part_sku"],
                "part_name": row["part_name"],
                "vehicle": f"{row['vehicle_make']} {row['vehicle_model']}",
                "vehicle_make": row["vehicle_make"],
                "zone": row["zone"],
                "rfq_7d_qty": rfq_7d,
                "rfq_30d_qty": rfq_30d,
                "completed_jobs_7d": jobs_7d,
                "velocity_ratio": velocity_ratio,
                "current_stock_qty": stock_qty,
                "stock_confidence": float(row["stock_confidence"]),
                "predicted_demand_units": predicted_units,
                "projected_shortage_units": shortage_gap,
                "urgency": urgency,
                "recommendation": (
                    f"Pre-position +{shortage_gap} units in {row['zone']} within {horizon_days}d "
                    f"(demand surging {velocity_ratio:.1f}x vs 30d baseline)."
                    if shortage_gap > 0
                    else f"Stock ({stock_qty} units) covers forecasted {horizon_days}d demand ({predicted_units} units)."
                ),
            }
        )

    urgency_rank = {"CRITICAL": 0, "HIGH": 1, "NORMAL": 2}
    hotspots.sort(
        key=lambda h: (
            urgency_rank[h["urgency"]],
            -h["projected_shortage_units"],
            -h["predicted_demand_units"],
        )
    )

    return {
        "horizon_days": horizon_days,
        "filters": {"zone": zone or "all", "make": make or "all"},
        "total_hotspots": len(hotspots),
        "critical_count": sum(1 for h in hotspots if h["urgency"] == "CRITICAL"),
        "hotspots": hotspots,
    }
