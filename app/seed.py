"""Deterministic Qatar & GCC auto-repair and spare-parts marketplace seed data."""

from __future__ import annotations

import math
import random
import sqlite3
from datetime import datetime, timedelta, timezone

from app.db import init_db

# Real Qatar zone coordinates (approximate centroids)
QATAR_ZONES: dict[str, tuple[float, float]] = {
    "Doha": (25.2854, 51.5310),
    "Industrial Area": (25.1995, 51.4480),
    "Lusail": (25.4195, 51.4906),
    "Al Wakrah": (25.1715, 51.6034),
    "Al Rayyan": (25.2919, 51.4244),
}


def seed_database(conn: sqlite3.Connection, force: bool = False) -> dict[str, int]:
    """Initialize schema and populate deterministic Qatar/GCC marketplace data."""
    init_db(conn)

    existing = conn.execute("SELECT COUNT(*) FROM garages").fetchone()[0]
    if existing > 0 and not force:
        return _table_counts(conn)

    if force:
        for table in [
            "historical_outcomes",
            "job_cards",
            "rfq_history",
            "part_requests",
            "supplier_quotes",
            "suppliers",
            "parts_catalog",
            "garages",
        ]:
            conn.execute(f"DELETE FROM {table}")

    now = datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone.utc)

    # 1. 12 Qatar/GCC Garages (includes verified newcomers for cold-start & 2 gaming/ghosting garages)
    garages = [
        ("grg_01", "Al-Futtaim Industrial Auto Care", "Industrial Area", 25.2010, 51.4510, "Toyota,Lexus,Nissan", "enterprise", 260.0, 4.8, 184, 3.5, 0.95, 0.03, 5, 8, 0, 0),
        ("grg_02", "Doha Express Cooling & AC", "Doha", 25.2820, 51.5240, "Toyota,Honda,Mitsubishi", "pro", 290.0, 4.7, 112, 4.2, 0.91, 0.05, 4, 6, 0, 0),
        ("grg_03", "Lusail Precision Motors", "Lusail", 25.4150, 51.4920, "Lexus,Toyota,Mercedes", "enterprise", 340.0, 4.9, 96, 5.0, 0.96, 0.02, 3, 6, 0, 0),
        ("grg_04", "Salwa Road Japanese Specialists", "Industrial Area", 25.2070, 51.4410, "Nissan,Toyota,Mitsubishi", "pro", 230.0, 4.6, 145, 6.0, 0.89, 0.07, 6, 8, 0, 0),
        ("grg_05", "Al Wakrah Family Garage", "Al Wakrah", 25.1750, 51.5980, "Toyota,Honda,Kia,Hyundai", "starter", 215.0, 4.5, 67, 7.5, 0.87, 0.08, 4, 5, 0, 0),
        ("grg_06", "Rayyan 4x4 & Desert Workshop", "Al Rayyan", 25.2890, 51.4280, "Toyota,Nissan,Lexus", "pro", 255.0, 4.7, 88, 4.8, 0.92, 0.04, 4, 6, 0, 0),
        # Verified newcomers (cold start: 0-2 reviews, great speed, clean completion)
        ("grg_07", "Pearl NextGen Diagnostics", "Doha", 25.2910, 51.5390, "Toyota,Lexus,Honda", "starter", 245.0, 5.0, 2, 3.0, 0.93, 0.02, 5, 5, 1, 0),
        ("grg_08", "Lusail Rapid Hybrid Lab", "Lusail", 25.4240, 51.4860, "Toyota,Lexus", "pro", 275.0, 0.0, 0, 3.8, 0.90, 0.04, 4, 5, 1, 0),
        # Solid generalist
        ("grg_09", "Gulf Coast Multi-Brand Service", "Doha", 25.2710, 51.5110, "Kia,Hyundai,Ford,Honda", "starter", 220.0, 4.4, 54, 8.5, 0.84, 0.10, 3, 6, 0, 0),
        ("grg_10", "Barwa Village Quick Fix", "Al Wakrah", 25.2190, 51.5760, "Mitsubishi,Nissan,Toyota", "starter", 210.0, 4.3, 41, 9.2, 0.82, 0.11, 2, 5, 0, 0),
        # High ghosting / cancellation enterprise garage (anti-gaming test case!)
        ("grg_11", "Flashy VIP Auto (High Ghosting)", "Doha", 25.2845, 51.5290, "Toyota,Lexus,Nissan", "enterprise", 240.0, 4.7, 75, 18.0, 0.54, 0.36, 5, 6, 0, 0),
        # Spam-flagged + suspiciously cheap garage (anti-gaming test case!)
        ("grg_12", "CheapFast Bait Workshop", "Industrial Area", 25.2030, 51.4495, "Toyota,Nissan,Honda", "starter", 90.0, 4.1, 19, 14.0, 0.61, 0.29, 6, 6, 0, 1),
    ]
    conn.executemany(
        """INSERT INTO garages (
            id, name, zone, lat, lng, specialties_csv, plan_tier, base_labor_qar,
            rating_avg, rating_count, avg_response_min, completion_rate, ghost_rate,
            available_slots, max_slots, verified_newcomer, is_spam_flagged
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        garages,
    )

    # 2. 10 Qatar/GCC High-Demand Parts Catalog
    parts = [
        ("SKU-TOY-AC-01", "AC Compressor (Land Cruiser / Prado)", "Toyota", "Land Cruiser", 1450.0, 2, 0.92, "Industrial Area", 25.1980, 51.4460),
        ("SKU-TOY-BRK-02", "Front Brake Pads Set OEM", "Toyota", "Camry", 320.0, 14, 0.96, "Industrial Area", 25.2005, 51.4500),
        ("SKU-NIS-RAD-03", "Aluminum Radiator Assembly", "Nissan", "Patrol", 1180.0, 1, 0.62, "Industrial Area", 25.1950, 51.4420),
        ("SKU-LEX-ALT-04", "Alternator 150A OEM", "Lexus", "LX570", 1680.0, 2, 0.88, "Doha", 25.2790, 51.5210),
        ("SKU-TOY-WP-05", "Engine Water Pump Assembly", "Toyota", "Hilux", 410.0, 7, 0.91, "Al Rayyan", 25.2880, 51.4300),
        ("SKU-MIT-SUS-06", "Front Control Arm & Bushings", "Mitsubishi", "Pajero", 560.0, 4, 0.78, "Industrial Area", 25.2020, 51.4470),
        ("SKU-HON-AC-07", "AC Condenser & Fan Shroud", "Honda", "Accord", 790.0, 3, 0.85, "Al Wakrah", 25.1740, 51.5990),
        ("SKU-NIS-TRN-08", "Transmission Mount Heavy Duty", "Nissan", "Patrol", 480.0, 2, 0.35, "Industrial Area", 25.1970, 51.4440),
        ("SKU-TOY-BAT-09", "AGM Heavy-Heat Battery 80Ah", "Toyota", "Land Cruiser", 620.0, 11, 0.95, "Doha", 25.2840, 51.5330),
        ("SKU-LEX-BRK-10", "Ventilated Brake Rotors Pair", "Lexus", "ES350", 890.0, 3, 0.84, "Lusail", 25.4170, 51.4880),
    ]
    conn.executemany(
        """INSERT INTO parts_catalog (
            sku, name, vehicle_make, vehicle_model, median_price_qar,
            stock_qty, stock_confidence, warehouse_zone, warehouse_lat, warehouse_lng
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        parts,
    )

    # 3. 8 Suppliers (OEM Dealers, Aftermarket Distributors, Scrap Warehouses)
    suppliers = [
        ("sup_01", "Qatar Genuine Parts Hub", "oem_dealer", "Industrial Area", 0.96, 0.95, 0),
        ("sup_02", "Al-Sadd Japanese Auto Parts", "oem_dealer", "Doha", 0.92, 0.91, 0),
        ("sup_03", "GCC Aftermarket Direct", "aftermarket", "Industrial Area", 0.88, 0.90, 0),
        ("sup_04", "Salwa FastParts Trading", "aftermarket", "Industrial Area", 0.85, 0.86, 0),
        ("sup_05", "Industrial St. 32 Verified Scrap", "scrap_warehouse", "Industrial Area", 0.83, 0.84, 0),
        ("sup_06", "Al Wakrah Salvage & Used OEM", "scrap_warehouse", "Al Wakrah", 0.79, 0.80, 0),
        # Unreliable / spammer supplier (anti-gaming test!)
        ("sup_07", "Mirage Deals Scrap (Lowball Spammer)", "scrap_warehouse", "Industrial Area", 0.42, 0.48, 3),
        ("sup_08", "Doha Ghost Parts Trader", "aftermarket", "Doha", 0.51, 0.55, 2),
    ]
    conn.executemany(
        """INSERT INTO suppliers (
            id, name, supplier_type, zone, reliability_score, fulfillment_rate, spam_strikes
        ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        suppliers,
    )

    # 4. Supplier Quotes across 3 RFQs (includes fake lowball <45% median & duplicate spam!)
    q_time = (now - timedelta(minutes=25)).isoformat()
    quotes = [
        # RFQ-101: Toyota Land Cruiser AC Compressor (median = 1450 QAR; 45% threshold = 652.5 QAR)
        ("qt_01", "RFQ-101", "SKU-TOY-AC-01", "sup_01", 1490.0, 2.0, "oem", 12, 0, q_time),
        ("qt_02", "RFQ-101", "SKU-TOY-AC-01", "sup_02", 1540.0, 1.5, "oem", 12, 0, q_time),
        ("qt_03", "RFQ-101", "SKU-TOY-AC-01", "sup_03", 1190.0, 3.0, "aftermarket", 6, 0, q_time),
        ("qt_04", "RFQ-101", "SKU-TOY-AC-01", "sup_05", 890.0, 2.5, "scrap", 3, 0, q_time),
        # Fake lowball (< 45% of 1450) + spam strikes!
        ("qt_05", "RFQ-101", "SKU-TOY-AC-01", "sup_07", 450.0, 1.0, "oem", 12, 0, q_time),
        # Duplicate spam listing from sup_07 for the exact same RFQ!
        ("qt_06", "RFQ-101", "SKU-TOY-AC-01", "sup_07", 460.0, 1.0, "oem", 12, 1, q_time),
        # Unreliable aftermarket quote
        ("qt_07", "RFQ-101", "SKU-TOY-AC-01", "sup_08", 1120.0, 6.0, "aftermarket", 1, 0, q_time),

        # RFQ-102: Nissan Patrol Radiator Assembly (median = 1180 QAR)
        ("qt_08", "RFQ-102", "SKU-NIS-RAD-03", "sup_01", 1220.0, 2.5, "oem", 12, 0, q_time),
        ("qt_09", "RFQ-102", "SKU-NIS-RAD-03", "sup_03", 960.0, 2.0, "aftermarket", 6, 0, q_time),
        ("qt_10", "RFQ-102", "SKU-NIS-RAD-03", "sup_04", 990.0, 1.5, "aftermarket", 6, 0, q_time),
        ("qt_11", "RFQ-102", "SKU-NIS-RAD-03", "sup_06", 740.0, 4.0, "scrap", 2, 0, q_time),
        ("qt_12", "RFQ-102", "SKU-NIS-RAD-03", "sup_07", 380.0, 1.0, "oem", 6, 0, q_time),

        # RFQ-103: Toyota Camry Front Brake Pads OEM (median = 320 QAR)
        ("qt_13", "RFQ-103", "SKU-TOY-BRK-02", "sup_01", 325.0, 1.5, "oem", 12, 0, q_time),
        ("qt_14", "RFQ-103", "SKU-TOY-BRK-02", "sup_02", 315.0, 2.0, "oem", 12, 0, q_time),
        ("qt_15", "RFQ-103", "SKU-TOY-BRK-02", "sup_03", 245.0, 2.0, "aftermarket", 6, 0, q_time),
        ("qt_16", "RFQ-103", "SKU-TOY-BRK-02", "sup_08", 110.0, 1.5, "oem", 3, 0, q_time),
    ]
    conn.executemany(
        """INSERT INTO supplier_quotes (
            id, rfq_id, part_sku, supplier_id, price_qar, delivery_hours,
            condition, warranty_months, is_duplicate_listing, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        quotes,
    )

    # 5. Competing Part Requests (multi-garage contention for scarce parts)
    req_time = (now - timedelta(minutes=8)).isoformat()
    part_requests = [
        # 5 garages competing for scarce AC Compressor (SKU-TOY-AC-01)
        ("pr_01", "SKU-TOY-AC-01", "grg_01", 2.5, req_time),  # Enterprise, fast, near warehouse
        ("pr_02", "SKU-TOY-AC-01", "grg_04", 3.0, req_time),  # Pro, very near warehouse, fast
        ("pr_03", "SKU-TOY-AC-01", "grg_07", 2.0, req_time),  # Starter verified newcomer, super fast!
        ("pr_04", "SKU-TOY-AC-01", "grg_11", 16.0, req_time), # Enterprise, HIGH ghosting & slow!
        ("pr_05", "SKU-TOY-AC-01", "grg_03", 4.5, req_time),  # Enterprise, Lusail (farther)
        # 4 garages competing for low-confidence Transmission Mount (SKU-NIS-TRN-08)
        ("pr_06", "SKU-NIS-TRN-08", "grg_04", 2.2, req_time),
        ("pr_07", "SKU-NIS-TRN-08", "grg_06", 4.0, req_time),
        ("pr_08", "SKU-NIS-TRN-08", "grg_10", 8.5, req_time),
        ("pr_09", "SKU-NIS-TRN-08", "grg_11", 19.0, req_time),
        # 4 garages competing for Nissan Patrol Radiator (SKU-NIS-RAD-03)
        ("pr_10", "SKU-NIS-RAD-03", "grg_01", 3.2, req_time),
        ("pr_11", "SKU-NIS-RAD-03", "grg_06", 2.8, req_time),
        ("pr_12", "SKU-NIS-RAD-03", "grg_02", 4.1, req_time),
        ("pr_13", "SKU-NIS-RAD-03", "grg_12", 12.0, req_time),
    ]
    conn.executemany(
        """INSERT INTO part_requests (
            id, part_sku, garage_id, garage_response_min, requested_at
        ) VALUES (?, ?, ?, ?, ?)""",
        part_requests,
    )

    # 6. 30-day RFQ History & Job Cards for SQL Demand Radar
    rng = random.Random(42)
    rfq_rows = []
    job_rows = []
    rfq_idx = 1
    job_idx = 1

    # Create realistic summer-heat surge in Industrial Area & Doha for AC & Radiator parts in last 7 days
    hotspots = [
        ("SKU-TOY-AC-01", "Toyota", "Industrial Area", 3, 14),
        ("SKU-TOY-AC-01", "Toyota", "Doha", 2, 10),
        ("SKU-NIS-RAD-03", "Nissan", "Industrial Area", 2, 11),
        ("SKU-TOY-BRK-02", "Toyota", "Doha", 4, 7),
        ("SKU-LEX-ALT-04", "Lexus", "Lusail", 1, 6),
        ("SKU-HON-AC-07", "Honda", "Al Wakrah", 1, 5),
        ("SKU-TOY-WP-05", "Toyota", "Al Rayyan", 2, 6),
        ("SKU-TOY-BAT-09", "Toyota", "Doha", 3, 8),
        ("SKU-MIT-SUS-06", "Mitsubishi", "Industrial Area", 2, 3),
        ("SKU-LEX-BRK-10", "Lexus", "Lusail", 2, 3),
    ]

    for sku, make, zone, early_count, recent_count in hotspots:
        # Earlier window: days 8..29 ago
        for _ in range(early_count):
            days_ago = rng.randint(8, 29)
            ts = (now - timedelta(days=days_ago, hours=rng.randint(1, 20))).isoformat()
            qty = rng.randint(1, 2)
            rfq_rows.append((f"rfqh_{rfq_idx:04d}", sku, zone, make, qty, ts))
            rfq_idx += 1
            gid = rng.choice(["grg_01", "grg_02", "grg_03", "grg_04", "grg_05", "grg_06"])
            job_rows.append((f"jc_{job_idx:04d}", gid, make, sku, zone, "completed", ts))
            job_idx += 1

        # Recent 7-day surge window: days 0..6 ago
        for _ in range(recent_count):
            days_ago = rng.randint(0, 6)
            ts = (now - timedelta(days=days_ago, hours=rng.randint(1, 20))).isoformat()
            qty = rng.randint(1, 3)
            rfq_rows.append((f"rfqh_{rfq_idx:04d}", sku, zone, make, qty, ts))
            rfq_idx += 1
            gid = rng.choice(["grg_01", "grg_02", "grg_03", "grg_04", "grg_05", "grg_06", "grg_07"])
            status = "completed" if rng.random() < 0.85 else "cancelled"
            job_rows.append((f"jc_{job_idx:04d}", gid, make, sku, zone, status, ts))
            job_idx += 1

    conn.executemany(
        "INSERT INTO rfq_history (id, part_sku, zone, vehicle_make, quantity, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        rfq_rows,
    )
    conn.executemany(
        "INSERT INTO job_cards (id, garage_id, vehicle_make, part_sku, zone, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        job_rows,
    )

    # 7. Historical Outcomes (240 synthetic WhatsApp booking interactions for ML v2 & A/B testing)
    # True underlying conversion mechanics strongly reward fast response, high completion, specialty match,
    # and heavily penalize gaming suspects and slow response — slightly different from naive v1 rule weights.
    outcomes = []
    garage_ids = [g[0] for g in garages]
    for i in range(1, 241):
        gid = garage_ids[i % len(garage_ids)]
        distance_km = round(rng.uniform(1.0, 22.0), 2)
        price_ratio = round(rng.uniform(0.35, 1.35), 2)
        specialty_match = rng.choice([1.0, 1.0, 0.6, 0.3])
        rating_bayesian = round(rng.uniform(3.7, 4.9), 2)
        response_min = round(rng.uniform(2.0, 24.0), 1)
        completion_rate = round(rng.uniform(0.50, 0.97), 2)
        is_gaming = 1 if (price_ratio < 0.45 or completion_rate < 0.62) else 0

        # Ground-truth logit for realistic booking conversion
        logit = (
            -1.4
            - 0.08 * distance_km
            - 1.1 * abs(price_ratio - 0.95)
            + 1.5 * specialty_match
            + 0.45 * (rating_bayesian - 4.0)
            - 0.16 * response_min
            + 2.8 * completion_rate
            - 2.6 * is_gaming
        )
        prob = 1.0 / (1.0 + math.exp(-logit))
        converted = 1 if rng.random() < prob else 0

        outcomes.append(
            (
                f"ho_{i:04d}",
                gid,
                distance_km,
                price_ratio,
                specialty_match,
                rating_bayesian,
                response_min,
                completion_rate,
                is_gaming,
                converted,
            )
        )

    conn.executemany(
        """INSERT INTO historical_outcomes (
            id, garage_id, distance_km, price_ratio, specialty_match,
            rating_bayesian, response_min, completion_rate, is_gaming_suspect, converted
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        outcomes,
    )

    conn.commit()
    return _table_counts(conn)


def _table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = [
        "garages",
        "parts_catalog",
        "suppliers",
        "supplier_quotes",
        "part_requests",
        "rfq_history",
        "job_cards",
        "historical_outcomes",
    ]
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
