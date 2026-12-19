"""Unit & integration tests for AutoRank GCC marketplace algorithm engines."""

from __future__ import annotations

import pytest

from app.db import get_connection
from app.engine.anti_gaming import bayesian_rating, haversine_km
from app.engine.demand_radar import compute_demand_radar
from app.engine.experiments import run_ab_experiment
from app.engine.matching import match_garages
from app.engine.priority import allocate_part_priority
from app.engine.supplier_ranker import rank_supplier_quotes
from app.seed import seed_database


@pytest.fixture
def db_conn():
    conn = get_connection(":memory:")
    seed_database(conn)
    yield conn
    conn.close()


def test_haversine_and_bayesian_cold_start():
    # Doha to Industrial Area is roughly 12-13 km
    dist = haversine_km(25.2854, 51.5310, 25.1995, 51.4480)
    assert 10.0 <= dist <= 15.0

    # A 1-review 5.0-star newcomer should be smoothed below a 180-review 4.8-star veteran
    newcomer_smoothed = bayesian_rating(5.0, 1)
    veteran_smoothed = bayesian_rating(4.8, 180)
    assert newcomer_smoothed < veteran_smoothed


def test_garage_matching_demotes_ghosting_and_spam_and_boosts_newcomer(db_conn):
    result = match_garages(
        db_conn,
        car_make="Toyota",
        car_model="Land Cruiser",
        service_type="AC Repair",
        lat=25.2854,
        lng=51.5310,
        max_budget_qar=300.0,
        enable_anti_gaming=True,
        top_k=12,
    )
    items = result["results"]
    assert len(items) == 12

    by_id = {g["garage_id"]: g for g in items}
    # Verified newcomer receives cold-start boost
    assert "COLD_START_BOOST" in by_id["grg_07"]["flags"]
    assert by_id["grg_07"]["boost"] > 0

    # High-ghosting enterprise garage & cheap bait workshop must be penalized below top 3
    assert "HIGH_GHOSTING_PENALTY" in by_id["grg_11"]["flags"]
    assert "SUSPECT_LOWBALL" in by_id["grg_12"]["flags"]
    assert "SPAM_FLAGGED" in by_id["grg_12"]["flags"]
    assert by_id["grg_11"]["rank"] > 4
    assert by_id["grg_12"]["rank"] > 6


def test_parts_priority_allocator_demotes_ghosting_enterprise_and_handles_low_confidence(
    db_conn,
):
    # Scarce AC Compressor (5 competing garages including high-ghosting Enterprise grg_11)
    ac_alloc = allocate_part_priority(
        db_conn, part_sku="SKU-TOY-AC-01", enable_anti_gaming=True
    )
    queue = ac_alloc["queue"]
    assert len(queue) == 5
    assert queue[0]["allocation_status"] == "ALLOCATED_FIRST_DIBS"
    # Reliable Enterprise grg_01 should beat high-ghosting Enterprise grg_11
    ranks = {q["garage_id"]: q["queue_position"] for q in queue}
    assert ranks["grg_01"] < ranks["grg_11"]
    assert ranks["grg_07"] < ranks["grg_11"]  # Fast reliable Starter beats ghosting Enterprise

    # Low stock confidence part triggers fast-track shorter hold timer
    low_conf = allocate_part_priority(
        db_conn, part_sku="SKU-NIS-TRN-08", enable_anti_gaming=True
    )
    assert low_conf["part"]["low_stock_confidence_warning"] is True
    assert low_conf["queue"][0]["hold_window_minutes"] == 8


def test_supplier_quote_ranker_flags_lowball_and_duplicate_spam(db_conn):
    ranked = rank_supplier_quotes(
        db_conn, rfq_id="RFQ-101", preferred_condition="any", enable_anti_gaming=True
    )
    quotes = ranked["quotes"]
    assert len(quotes) == 7

    # Top quote should be a legitimate trusted supplier (not sup_07 lowball spammer)
    assert quotes[0]["supplier_id"] in ("sup_01", "sup_02", "sup_03")

    by_id = {q["quote_id"]: q for q in quotes}
    assert "SUSPECT_LOWBALL" in by_id["qt_05"]["flags"]
    assert "DUPLICATE_SPAM" in by_id["qt_06"]["flags"]
    assert by_id["qt_05"]["rank"] > 4
    assert by_id["qt_06"]["rank"] > 5


def test_demand_radar_sql_identifies_critical_hotspots(db_conn):
    radar = compute_demand_radar(db_conn, zone="Industrial Area", horizon_days=7)
    assert radar["total_hotspots"] > 0
    assert radar["critical_count"] >= 1
    top = radar["hotspots"][0]
    assert top["zone"] == "Industrial Area"
    assert top["urgency"] == "CRITICAL"
    assert top["projected_shortage_units"] > 0


def test_ab_experiment_ml_v2_improves_over_rule_based_v1(db_conn):
    report = run_ab_experiment(db_conn, group_size=4, seed=42)
    v1 = report["variant_a_rule_based_v1"]
    v2 = report["variant_b_ml_assisted_v2"]

    assert report["slates_compared"] >= 10
    # Learned ML v2 with anti-gaming guardrail should beat naive v1 on conversion or response & gaming suppression
    assert v2["gaming_suppression_rate_pct"] >= v1["gaming_suppression_rate_pct"]
    assert v2["top1_conversion_rate_pct"] >= v1["top1_conversion_rate_pct"]
    assert report["learned_v2_weights"]["gaming_flag"] < 0
