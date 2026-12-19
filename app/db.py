"""SQLite database layer with explicit relational schema, constraints, and indexes."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "autorank_gcc.sqlite"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS garages (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    zone TEXT NOT NULL,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    specialties_csv TEXT NOT NULL,
    plan_tier TEXT NOT NULL CHECK (plan_tier IN ('starter', 'pro', 'enterprise')),
    base_labor_qar REAL NOT NULL CHECK (base_labor_qar > 0),
    rating_avg REAL NOT NULL CHECK (rating_avg >= 0.0 AND rating_avg <= 5.0),
    rating_count INTEGER NOT NULL CHECK (rating_count >= 0),
    avg_response_min REAL NOT NULL CHECK (avg_response_min > 0),
    completion_rate REAL NOT NULL CHECK (completion_rate >= 0.0 AND completion_rate <= 1.0),
    ghost_rate REAL NOT NULL CHECK (ghost_rate >= 0.0 AND ghost_rate <= 1.0),
    available_slots INTEGER NOT NULL CHECK (available_slots >= 0),
    max_slots INTEGER NOT NULL CHECK (max_slots > 0),
    verified_newcomer INTEGER NOT NULL DEFAULT 0 CHECK (verified_newcomer IN (0, 1)),
    is_spam_flagged INTEGER NOT NULL DEFAULT 0 CHECK (is_spam_flagged IN (0, 1))
);

CREATE TABLE IF NOT EXISTS parts_catalog (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    vehicle_make TEXT NOT NULL,
    vehicle_model TEXT NOT NULL,
    median_price_qar REAL NOT NULL CHECK (median_price_qar > 0),
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0),
    stock_confidence REAL NOT NULL CHECK (stock_confidence >= 0.0 AND stock_confidence <= 1.0),
    warehouse_zone TEXT NOT NULL,
    warehouse_lat REAL NOT NULL,
    warehouse_lng REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS suppliers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    supplier_type TEXT NOT NULL CHECK (supplier_type IN ('oem_dealer', 'aftermarket', 'scrap_warehouse')),
    zone TEXT NOT NULL,
    reliability_score REAL NOT NULL CHECK (reliability_score >= 0.0 AND reliability_score <= 1.0),
    fulfillment_rate REAL NOT NULL CHECK (fulfillment_rate >= 0.0 AND fulfillment_rate <= 1.0),
    spam_strikes INTEGER NOT NULL DEFAULT 0 CHECK (spam_strikes >= 0)
);

CREATE TABLE IF NOT EXISTS supplier_quotes (
    id TEXT PRIMARY KEY,
    rfq_id TEXT NOT NULL,
    part_sku TEXT NOT NULL REFERENCES parts_catalog(sku) ON DELETE CASCADE,
    supplier_id TEXT NOT NULL REFERENCES suppliers(id) ON DELETE CASCADE,
    price_qar REAL NOT NULL CHECK (price_qar > 0),
    delivery_hours REAL NOT NULL CHECK (delivery_hours > 0),
    condition TEXT NOT NULL CHECK (condition IN ('oem', 'aftermarket', 'scrap')),
    warranty_months INTEGER NOT NULL CHECK (warranty_months >= 0),
    is_duplicate_listing INTEGER NOT NULL DEFAULT 0 CHECK (is_duplicate_listing IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS part_requests (
    id TEXT PRIMARY KEY,
    part_sku TEXT NOT NULL REFERENCES parts_catalog(sku) ON DELETE CASCADE,
    garage_id TEXT NOT NULL REFERENCES garages(id) ON DELETE CASCADE,
    garage_response_min REAL NOT NULL CHECK (garage_response_min > 0),
    requested_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rfq_history (
    id TEXT PRIMARY KEY,
    part_sku TEXT NOT NULL REFERENCES parts_catalog(sku) ON DELETE CASCADE,
    zone TEXT NOT NULL,
    vehicle_make TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_cards (
    id TEXT PRIMARY KEY,
    garage_id TEXT NOT NULL REFERENCES garages(id) ON DELETE CASCADE,
    vehicle_make TEXT NOT NULL,
    part_sku TEXT NOT NULL REFERENCES parts_catalog(sku) ON DELETE CASCADE,
    zone TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('completed', 'cancelled', 'ghosted')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS historical_outcomes (
    id TEXT PRIMARY KEY,
    garage_id TEXT NOT NULL REFERENCES garages(id) ON DELETE CASCADE,
    distance_km REAL NOT NULL,
    price_ratio REAL NOT NULL,
    specialty_match REAL NOT NULL,
    rating_bayesian REAL NOT NULL,
    response_min REAL NOT NULL,
    completion_rate REAL NOT NULL,
    is_gaming_suspect INTEGER NOT NULL CHECK (is_gaming_suspect IN (0, 1)),
    converted INTEGER NOT NULL CHECK (converted IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_rfq_history_demand
    ON rfq_history(zone, created_at, part_sku);
CREATE INDEX IF NOT EXISTS idx_job_cards_demand
    ON job_cards(zone, created_at, part_sku);
CREATE INDEX IF NOT EXISTS idx_supplier_quotes_rfq
    ON supplier_quotes(rfq_id, part_sku);
"""


def resolve_db_path(db_path: str | Path | None = None) -> str:
    if db_path is not None:
        return str(db_path)
    env_path = os.environ.get("AUTORANK_DB_PATH")
    if env_path:
        return env_path
    return str(DEFAULT_DB_PATH)


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    target = resolve_db_path(db_path)
    if target != ":memory:":
        Path(target).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)
    conn.commit()
