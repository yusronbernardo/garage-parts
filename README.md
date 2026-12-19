# AutoRank GCC — Garage & Auto-Parts Marketplace Ranking Engine

A **100% Python + SQL** matching, scarce-parts allocation, supplier/scrap quote ranking, demand forecasting, anti-gaming, and A/B experimentation engine designed for **WhatsApp-first auto-repair & spare-parts marketplaces in Qatar and the GCC**.

## Why This Architecture Matters (Plain-English Overview for Founders)

Marketplaces break when ranking is either a black box or easy to game. AutoRank GCC solves the 5 core marketplace algorithm loops transparently:

1. **Garage Matching Engine (`app/engine/matching.py`)**
   - Ranks workshops for a car owner's repair request by **Haversine distance (km)**, **fair price fit**, **vehicle make specialty**, **slot availability**, **Bayesian-smoothed ratings**, and **WhatsApp response speed**.
   - **Cold Start Solution:** Uses Bayesian rating smoothing (`m = 5`, prior `C = 4.2`) so a 1-review 5-star garage doesn't beat a 180-review veteran, while giving verified newcomers a small `+0.05` discovery boost so good new garages still get their first jobs.
2. **Parts Priority Allocator (`app/engine/priority.py`)**
   - Resolves contention when multiple garages want the same scarce part using **plan tier**, **response time**, **completion rate**, **distance to warehouse**, and **stock confidence**.
   - **Fairness + Speed:** Paid tiers get a meaningful edge, but reliable/fast Starter garages still beat high-ghosting Enterprise accounts. Low stock confidence automatically shortens hold windows (`8m` vs `15m`) so inventory never stalls.
3. **Supplier & Scrap Quote Ranker + Anti-Gaming (`app/engine/supplier_ranker.py`, `app/engine/anti_gaming.py`)**
   - Ranks OEM, aftermarket, and scrap quotes by price competitiveness, delivery hours, condition preference, warranty, and seller trust.
   - Automatically detects and penalizes **fake lowball quotes (`< 45%` of market median)**, **duplicate spam listings**, and **unreliable/high-ghosting accounts**.
4. **Demand Radar (`app/engine/demand_radar.py`)**
   - Pure analytical SQL over 30-day RFQ history and completed job cards comparing **7-day surge velocity vs. 30-day baseline** per Qatar zone (*Doha, Industrial Area, Lusail, Al Wakrah, Al Rayyan*) to flag `CRITICAL` stock shortages early.
5. **Rule-Based v1 → ML-Assisted v2 A/B Simulator (`app/engine/experiments.py`)**
   - Starts with auditable Day-1 rule weights (`v1`), trains a lightweight **pure-Python L2-regularized Logistic Regression scorer (`v2`)** on historical booking outcomes, and runs an offline A/B slate replay comparing conversion lift, response time saved, and gaming suppression.

---

## Quick Start

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open:
- **Interactive 5-Tab Founder Simulator:** `http://127.0.0.1:8000/`
- **Interactive OpenAPI / Swagger Docs:** `http://127.0.0.1:8000/docs`

## Run Automated Tests

```bash
pytest -v
```

## Project Structure

```text
garage-parts-ranking-engine/
├── app/
│   ├── db.py                    # Explicit SQLite schema (8 tables, constraints, indexes)
│   ├── seed.py                  # Deterministic Qatar/GCC marketplace seed data
│   ├── main.py                  # FastAPI REST endpoints + Pydantic v2 validation
│   ├── static/index.html        # 5-tab interactive simulator UI (live weight tuning)
│   └── engine/
│       ├── anti_gaming.py       # Haversine, Bayesian cold-start, lowball/spam/ghosting rules
│       ├── matching.py          # Garage Matching Engine
│       ├── priority.py          # Scarce Parts Priority Allocator
│       ├── supplier_ranker.py   # OEM / Aftermarket / Scrap Quote Ranker
│       ├── demand_radar.py      # SQL 7d vs 30d Demand Forecasting
│       └── experiments.py       # Pure-Python Logistic Regression v2 & A/B Simulator
├── docs/                        # Blueprint (Brief, Flow, PRD, ERD, Phases, Pitch)
└── tests/
    ├── test_algorithms.py       # Unit & edge-case tests for all 5 engines
    └── test_api.py              # End-to-end FastAPI endpoint tests
```
