"""FastAPI endpoint tests for AutoRank GCC."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_api_endpoints_end_to_end(tmp_path: Path):
    os.environ["AUTORANK_DB_PATH"] = str(tmp_path / "test_api.sqlite")
    with TestClient(app) as client:
        # 1. Dashboard HTML
        home = client.get("/")
        assert home.status_code == 200
        assert "AutoRank GCC" in home.text

        # 2. Metadata
        meta = client.get("/api/meta")
        assert meta.status_code == 200
        assert meta.json()["garages_count"] == 12

        # 3. Garage Matching
        match = client.post(
            "/api/match/garages",
            json={
                "car_make": "Toyota",
                "car_model": "Land Cruiser",
                "service_type": "AC Repair",
                "lat": 25.2854,
                "lng": 51.5310,
                "max_budget_qar": 300,
                "enable_anti_gaming": True,
            },
        )
        assert match.status_code == 200
        assert len(match.json()["results"]) > 0

        # 4. Parts Priority
        prio = client.post(
            "/api/allocate/part-priority",
            json={"part_sku": "SKU-TOY-AC-01", "enable_anti_gaming": True},
        )
        assert prio.status_code == 200
        assert prio.json()["queue"][0]["queue_position"] == 1

        # 5. Supplier Quotes Ranker
        quotes = client.post(
            "/api/rank/quotes",
            json={"rfq_id": "RFQ-101", "preferred_condition": "oem"},
        )
        assert quotes.status_code == 200
        assert len(quotes.json()["quotes"]) == 7

        # 6. Demand Radar
        radar = client.get("/api/demand-radar?zone=Doha&horizon_days=7")
        assert radar.status_code == 200
        assert radar.json()["total_hotspots"] > 0

        # 7. A/B Experiment
        ab = client.post("/api/experiments/ab-test", json={"group_size": 4, "seed": 42})
        assert ab.status_code == 200
        assert "founder_summary" in ab.json()

        # 8. Validation error (negative budget)
        bad = client.post(
            "/api/match/garages",
            json={"car_make": "Toyota", "max_budget_qar": -50},
        )
        assert bad.status_code == 422
