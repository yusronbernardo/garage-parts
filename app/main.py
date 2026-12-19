"""FastAPI application serving AutoRank GCC APIs and the Interactive Founder Dashboard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.db import get_connection
from app.engine.demand_radar import compute_demand_radar
from app.engine.experiments import run_ab_experiment
from app.engine.matching import DEFAULT_MATCH_WEIGHTS, match_garages
from app.engine.priority import allocate_part_priority
from app.engine.supplier_ranker import rank_supplier_quotes
from app.seed import QATAR_ZONES, seed_database

STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"


def _get_seeded_conn():
    conn = get_connection()
    seed_database(conn)
    return conn


@asynccontextmanager
async def lifespan(_app: FastAPI):
    conn = _get_seeded_conn()
    conn.close()
    yield


app = FastAPI(
    title="AutoRank GCC — Garage & Auto-Parts Marketplace Ranking Engine",
    version="1.0.0",
    description=(
        "Python + SQL matching, scarce-parts priority allocation, supplier/scrap quote ranking, "
        "demand forecasting, anti-gaming rules, and Rule-Based v1 vs ML v2 A/B experimentation "
        "tailored for WhatsApp-first auto-repair marketplaces in Qatar & the GCC."
    ),
    lifespan=lifespan,
)


class MatchWeightsInput(BaseModel):
    distance: float = Field(default=DEFAULT_MATCH_WEIGHTS["distance"], ge=0.0, le=1.0)
    price: float = Field(default=DEFAULT_MATCH_WEIGHTS["price"], ge=0.0, le=1.0)
    specialty: float = Field(default=DEFAULT_MATCH_WEIGHTS["specialty"], ge=0.0, le=1.0)
    availability: float = Field(
        default=DEFAULT_MATCH_WEIGHTS["availability"], ge=0.0, le=1.0
    )
    rating: float = Field(default=DEFAULT_MATCH_WEIGHTS["rating"], ge=0.0, le=1.0)
    response_speed: float = Field(
        default=DEFAULT_MATCH_WEIGHTS["response_speed"], ge=0.0, le=1.0
    )


class MatchGaragesRequest(BaseModel):
    car_make: str = Field(default="Toyota", min_length=2, max_length=40)
    car_model: str = Field(default="Land Cruiser", min_length=1, max_length=60)
    service_type: str = Field(default="AC Compressor Replacement", min_length=2, max_length=80)
    lat: float = Field(default=25.2854, ge=-90.0, le=90.0)
    lng: float = Field(default=51.5310, ge=-180.0, le=180.0)
    max_budget_qar: float = Field(default=300.0, gt=0.0)
    weights: MatchWeightsInput | None = None
    enable_anti_gaming: bool = True
    top_k: int = Field(default=10, ge=1, le=20)


class AllocatePriorityRequest(BaseModel):
    part_sku: str = Field(default="SKU-TOY-AC-01", min_length=3)
    competing_garage_ids: list[str] | None = None
    enable_anti_gaming: bool = True


class RankQuotesRequest(BaseModel):
    rfq_id: str = Field(default="RFQ-101", min_length=3)
    preferred_condition: str = Field(
        default="any", pattern="^(any|oem|aftermarket|scrap)$"
    )
    enable_anti_gaming: bool = True


class AbTestRequest(BaseModel):
    group_size: int = Field(default=4, ge=2, le=8)
    seed: int = Field(default=42, ge=1, le=99999)


@app.get("/", response_class=HTMLResponse)
def serve_dashboard() -> HTMLResponse:
    if not STATIC_INDEX.exists():
        raise HTTPException(status_code=404, detail="Dashboard UI not found.")
    return HTMLResponse(content=STATIC_INDEX.read_text(encoding="utf-8"))


@app.get("/api/meta")
def get_metadata() -> dict[str, Any]:
    conn = _get_seeded_conn()
    try:
        parts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.sku, p.name, p.vehicle_make, p.vehicle_model, p.stock_qty,
                       p.stock_confidence, p.warehouse_zone,
                       COUNT(pr.id) AS active_requests
                FROM parts_catalog p
                LEFT JOIN part_requests pr ON pr.part_sku = p.sku
                GROUP BY p.sku
                ORDER BY active_requests DESC, p.sku ASC
                """
            ).fetchall()
        ]
        rfqs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT sq.rfq_id, sq.part_sku, p.name AS part_name,
                       p.vehicle_make, p.vehicle_model, COUNT(*) AS quote_count
                FROM supplier_quotes sq
                JOIN parts_catalog p ON p.sku = sq.part_sku
                GROUP BY sq.rfq_id, sq.part_sku
                ORDER BY sq.rfq_id ASC
                """
            ).fetchall()
        ]
        garages_count = conn.execute("SELECT COUNT(*) FROM garages").fetchone()[0]
        return {
            "zones": [
                {"name": name, "lat": coords[0], "lng": coords[1]}
                for name, coords in QATAR_ZONES.items()
            ],
            "default_weights": DEFAULT_MATCH_WEIGHTS,
            "parts": parts,
            "rfqs": rfqs,
            "garages_count": garages_count,
        }
    finally:
        conn.close()


@app.post("/api/match/garages")
def api_match_garages(payload: MatchGaragesRequest) -> dict[str, Any]:
    conn = _get_seeded_conn()
    try:
        return match_garages(
            conn,
            car_make=payload.car_make,
            car_model=payload.car_model,
            service_type=payload.service_type,
            lat=payload.lat,
            lng=payload.lng,
            max_budget_qar=payload.max_budget_qar,
            weights=payload.weights.model_dump() if payload.weights else None,
            enable_anti_gaming=payload.enable_anti_gaming,
            top_k=payload.top_k,
        )
    finally:
        conn.close()


@app.post("/api/allocate/part-priority")
def api_allocate_priority(payload: AllocatePriorityRequest) -> dict[str, Any]:
    conn = _get_seeded_conn()
    try:
        return allocate_part_priority(
            conn,
            part_sku=payload.part_sku,
            competing_garage_ids=payload.competing_garage_ids,
            enable_anti_gaming=payload.enable_anti_gaming,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/rank/quotes")
def api_rank_quotes(payload: RankQuotesRequest) -> dict[str, Any]:
    conn = _get_seeded_conn()
    try:
        return rank_supplier_quotes(
            conn,
            rfq_id=payload.rfq_id,
            preferred_condition=payload.preferred_condition,
            enable_anti_gaming=payload.enable_anti_gaming,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@app.get("/api/demand-radar")
def api_demand_radar(
    zone: str | None = Query(default=None),
    make: str | None = Query(default=None),
    horizon_days: int = Query(default=7, ge=1, le=30),
) -> dict[str, Any]:
    conn = _get_seeded_conn()
    try:
        return compute_demand_radar(
            conn,
            zone=zone,
            make=make,
            horizon_days=horizon_days,
        )
    finally:
        conn.close()


@app.post("/api/experiments/ab-test")
def api_ab_test(payload: AbTestRequest) -> dict[str, Any]:
    conn = _get_seeded_conn()
    try:
        return run_ab_experiment(
            conn,
            group_size=payload.group_size,
            seed=payload.seed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()
