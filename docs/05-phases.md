# 05 — Development Phases

Setiap fase dikerjakan berurutan dan diverifikasi sebelum melangkah ke fase berikutnya.

## Fase 1: Project Foundation, SQLite Schema & Qatar/GCC Realistic Seed Data
- Setup struktur proyek Python di `garage-parts-ranking-engine/` (`requirements.txt`, `app/`, `tests/`).
- Implementasi `app/db.py` (skema SQL sesuai `docs/04-erd.md` + indexes + constraints).
- Implementasi `app/seed.py` (dataset deterministik realistis Qatar/GCC: 12 bengkel termasuk *verified newcomer* untuk uji cold-start dan 2 bengkel *ghosting/spam* untuk uji anti-gaming; 10 sparepart katalog; 8 supplier OEM/Aftermarket/Scrap; 20+ quotes termasuk *fake lowball* & *duplicate spam*; histori 30 hari RFQ + Job Cards; serta 200+ baris `historical_outcomes` untuk training & A/B testing).
- **DoD:** Database ter-inisialisasi & ter-seed otomatis tanpa error, seluruh jumlah baris dan integritas relasi terverifikasi.

## Fase 2: Core Algorithm Engines (Matching, Priority Allocation, Supplier Ranker & Anti-Gaming)
- Implementasi `app/engine/anti_gaming.py`: aturan deteksi *fake lowball*, *duplicate spam*, *high ghosting*, dan *Bayesian cold-start smoothing*.
- Implementasi `app/engine/matching.py`: Garage Matching Engine (Haversine distance, price, specialty, availability, rating, response speed + plain-English explanation).
- Implementasi `app/engine/priority.py`: Parts Priority Allocator (plan tier, response time, completion rate, distance, stock confidence + fairness cap & hold timer).
- Implementasi `app/engine/supplier_ranker.py`: Supplier/Scrap Quote Ranker (price vs median, delivery ETA, condition, warranty, reliability + anti-gaming flags).
- **DoD:** Unit test `pytest` untuk semua skenario happy path + edge cases (cold start, fake lowball demotion, duplicate spam, ghosting penalty) lulus 100%.

## Fase 3: Demand Radar (SQL Analytics) & Rule-Based v1 vs ML-Assisted v2 A/B Simulator
- Implementasi `app/engine/demand_radar.py`: Query SQL analitik 7d vs 30d velocity per zona/part/vehicle make + prediksi stok & tingkat urgensi.
- Implementasi `app/engine/experiments.py`: Pure-Python L2 Logistic Regression scorer (`v2`) dilatih dari `historical_outcomes` + offline A/B test runner membandingkan `v1` vs `v2` (conversion rate, avg response time, fairness exposure, gaming suppression).
- **DoD:** Demand Radar menghasilkan prediksi akurat dari SQL, dan A/B test membuktikan peningkatan metrik `v2` dibanding `v1` secara konsisten di test.

## Fase 4: FastAPI REST API & Interactive Founder Dashboard
- Implementasi `app/main.py` dengan seluruh endpoint tervalidasi Pydantic (`/api/match/garages`, `/api/allocate/part-priority`, `/api/rank/quotes`, `/api/demand-radar`, `/api/experiments/ab-test`, `/api/meta`).
- Implementasi `app/static/index.html` — dashboard 5 tab bersih & interaktif (slider bobot, toggle anti-gaming, visualisasi skor, explanation chips, dan tombol jalankan A/B test).
- **DoD:** Server berjalan mulus via `uvicorn`, seluruh endpoint merespons 200/422 sesuai skema, dan UI di browser terverifikasi tanpa error.

## Fase 5: Complete Test Suite, Documentation & Apply Readiness
- Lengkapi `tests/test_algorithms.py` dan `tests/test_api.py`.
- Tulis `README.md` profesional dalam bahasa Inggris yang jelas untuk founder non-teknis maupun reviewer teknis (dilengkapi contoh penjelasan algoritma, arsitektur, dan cara jalan lokal).
- Verifikasi akhir `pytest -v` 100% pass + live smoke test ke server lokal.
