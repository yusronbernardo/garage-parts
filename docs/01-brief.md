# 01 — Project Brief: Garage & Auto-Parts Marketplace Ranking Engine

## 1. Ringkasan Proyek
Membangun **AutoRank GCC** (`garage-parts-ranking-engine`) — sebuah *pure-Python + SQL* matching, ranking, allocation, dan demand-forecasting engine yang dirancang khusus untuk **WhatsApp-first garage management & auto-parts marketplace** di kawasan **Qatar & GCC** (Doha, Industrial Area, Lusail, Al Wakrah, Al Rayyan).

Proyek ini memodelkan inti keputusan algoritma di marketplace otomotif:
1. **Garage Matching Engine** (pemilik mobil → bengkel paling tepat).
2. **Parts Priority Allocator** (rebutan sparepart langka antar bengkel secara adil dan cepat).
3. **Supplier & Scrap Quote Ranker** (mengurutkan penawaran sparepart baru/OEM/aftermarket/scrap).
4. **Demand Radar** (prediksi kebutuhan sparepart per zona & waktu dari histori RFQ + job cards).
5. **Anti-Gaming & Cold-Start Rules** (menghukum spam/fake lowball/ghosting dan memberi kesempatan adil bagi bengkel baru yang terverifikasi).
6. **Rule-Based v1 → ML-Assisted v2 Evolution + A/B Experiment Simulator** (membuktikan transisi dari *weighted scoring* yang transparan ke *logistic/ridge-style learned scoring* dengan evaluasi A/B test nyata).

## 2. Tujuan Utama
- Membuktikan kemampuan nyata sebagai **Algorithm Engineer** dengan stack **100% Python + SQL (SQLite)**:
  - Desain *multi-factor scoring models*, normalisasi fitur, *tie-breaking*, dan *fairness constraints*.
  - Penanganan dinamika marketplace nyata: **supply/demand imbalance**, **cold start**, **fraud/gaming**, dan **offline A/B experimentation**.
  - **Founder-Friendly Explainability:** Setiap keputusan ranking disertai *reason chips* dan breakdown kontribusi skor dalam bahasa Inggris sederhana sehingga founder non-teknis langsung paham *mengapa* suatu bengkel atau supplier menang.
- Menyediakan **Interactive Web Simulator (FastAPI + Lightweight HTML/Tailwind UI)** agar founder dapat langsung menggeser *slider bobot*, menyalakan/mematikan aturan anti-gaming, menguji skenario rebutan sparepart, dan menjalankan simulasi A/B test langsung di browser.

## 3. Target Pengguna
1. **Non-Technical Startup Founders (e.g., Gartally):** Menguji logika ranking secara visual, melihat transparansi alasan skor, dan memahami dampak bisnis dari perubahan bobot (*conversion rate*, *avg response time*, *fairness*).
2. **Engineering & Data Leads:** Menilai kebersihan kode Python, kualitas query SQL relasional, kejelasan desain matematis algoritma, dan kelengkapan unit/integration test (`pytest`).

## 4. Asumsi & Konteks Domain (Qatar / GCC)
- Zona geografis sintetis menggunakan koordinat GPS nyata sekitar **Doha, Industrial Area (Salwa Rd), Lusail, Al Wakrah, dan Al Rayyan** dengan perhitungan jarak **Haversine (km)**.
- Merek mobil & sparepart realistis pasar GCC: **Toyota Land Cruiser / Camry, Nissan Patrol, Lexus LX/ES, Mitsubishi Pajero, Honda Accord** — dengan sparepart kritis iklim panas seperti *AC Compressor, Radiator Assembly, Brake Pads OEM, Alternator, Water Pump, Transmission Mount*.
- Data sintetis (*deterministic seed*) sehingga hasil simulasi dan pengujian selalu konsisten dan reproducible.

## 5. Ruang Lingkup (Scope)

### In-Scope (MVP)
- **Pure Python Core (`app/engine/`):**
  - `matching.py`: Garage matching dengan normalisasi min-max/decay, Haversine distance, specialty match, availability, rating (Bayesian smoothed), response speed, dan cold-start boost.
  - `priority.py`: Parts priority allocation saat beberapa bengkel meminta sparepart stok terbatas (plan tier, response time, completion rate, distance, stock confidence + anti-starvation).
  - `supplier_ranker.py`: Ranking quote dari supplier & scrap warehouse (price competitiveness, delivery ETA, condition OEM/Aftermarket/Scrap, warranty months, seller reliability).
  - `demand_radar.py`: Agregasi SQL + *weighted moving demand & trend velocity* untuk memprediksi permintaan sparepart 7–14 hari ke depan per zona & kendaraan.
  - `anti_gaming.py`: Deteksi dan penalti otomatis untuk *fake lowball quote* (< 45% harga pasar median), *spam/duplicate listing*, dan *high ghosting / cancellation rate*.
  - `experiments.py`: Offline A/B test simulator membandingkan **Variant A (Rule-Based v1)** vs **Variant B (ML-Assisted Logistic Scorer v2)** yang dilatih dari data histori booking/conversion di SQLite.
- **SQLite Relational Database (`app/db.py` + `app/seed.py`):**
  - Skema relasional bersih + query SQL analitik nyata untuk Demand Radar & fitur historis.
- **FastAPI REST API + Interactive Web Dashboard (`app/main.py` + `app/static/index.html`):**
  - 5 tab interaktif: *Garage Matcher*, *Parts Priority*, *Supplier Ranker*, *Demand Radar*, dan *A/B Test & Anti-Gaming*.
- **Automated Tests (`tests/`):**
  - `pytest` covering semua 5 modul algoritma, cold-start, anti-gaming penalties, SQL demand radar, A/B test metrics, dan FastAPI endpoints.

### Out-of-Scope
- Integrasi langsung WhatsApp Business API (simulasi payload request/quote mengikuti format pesan WhatsApp-first agar 100% *self-contained*).
- Training deep learning / GPU cluster (menggunakan pure Python / NumPy / scikit-learn ringan yang bisa jalan instan di laptop mana saja tanpa dependensi berat).
