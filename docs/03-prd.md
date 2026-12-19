# 03 — Product Requirements Document (PRD)

## 1. Daftar Fitur & Spesifikasi Fungsional

### F1. Garage Matching Engine (`POST /api/match/garages`)
- **Input:** `car_make`, `car_model`, `service_type`, `lat`, `lng`, `max_budget_qar`, opsional `weights` custom & `enable_anti_gaming` toggle.
- **Faktor Skor (0.0 – 1.0, total bobot dinormalisasi = 1.0):**
  1. `distance_score`: Exponential decay berdasarkan jarak Haversine (`exp(-distance_km / 10)`).
  2. `price_score`: Kedekatan estimasi biaya bengkel terhadap budget & median pasar (terlalu mahal turun; terlalu murah tidak wajar kena cek anti-gaming).
  3. `specialty_score`: `1.0` exact make match (misal Toyota/Lexus specialist), `0.6` general GCC specialist, `0.3` mismatch.
  4. `availability_score`: Slot kosong hari ini (`available_slots / capacity`).
  5. `rating_score`: Bayesian smoothed rating (`m = 5`, prior `C = 4.2`).
  6. `response_speed_score`: Semakin cepat rata-rata balas WhatsApp (dalam menit), semakin mendekati `1.0`.
- **Output:** Daftar bengkel terurut beserta `final_score`, `score_breakdown`, `flags` (misal `COLD_START_BOOST`, `HIGH_GHOSTING_PENALTY`), dan `plain_english_reason`.

### F2. Parts Priority Allocator (`POST /api/allocate/part-priority`)
- **Input:** `part_sku`, daftar `competing_garage_ids` (atau ambil otomatis dari permintaan aktif untuk SKU tersebut), `enable_anti_gaming` toggle.
- **Faktor Skor:**
  1. `plan_tier_score`: `enterprise = 1.0`, `pro = 0.78`, `starter = 0.55` (cukup memberi nilai bisnis tanpa membuat tier rendah mati total — menjaga *marketplace fairness*).
  2. `response_time_score`: Kecepatan bengkel merespons penawaran part.
  3. `completion_rate_score`: Persentase order part yang benar-benar diselesaikan tanpa batal sepihak.
  4. `distance_score`: Jarak bengkel ke gudang sparepart terkait.
  5. `stock_confidence_score`: Kepercayaan stok gudang (`0..1`) yang memengaruhi *allocation window* (TTL hold menit).
- **Output:** Urutan prioritas bengkel yang mendapat alokasi pertama, durasi *hold timer* (misal 15 menit sebelum lanjut ke antrean #2), dan alasan bisnis yang transparan.

### F3. Supplier & Scrap Quote Ranker (`POST /api/rank/quotes`)
- **Input:** `rfq_id` (atau custom quotes list), `preferred_condition` (`any` | `oem` | `aftermarket` | `scrap`), `enable_anti_gaming` toggle.
- **Faktor Skor:**
  1. `price_score`: Kompetitif terhadap median harga RFQ (setelah filter anti-lowball).
  2. `delivery_score`: Estimasi jam pengiriman di area Qatar/GCC.
  3. `condition_score`: Bobot kondisi `oem` > `aftermarket` > `scrap` (disesuaikan dengan preferensi buyer).
  4. `warranty_score`: Durasi garansi (0–12 bulan).
  5. `reliability_score`: Reputasi historis penjual (ketepatan stok & minim komplain).
- **Output:** Daftar quote terurut + flag anti-gaming (`SUSPECT_LOWBALL`, `DUPLICATE_SPAM`, `UNRELIABLE_SELLER`) + penjelasan sederhana.

### F4. Demand Radar (`GET /api/demand-radar`)
- **Query Params:** Opsional `zone`, `make`, `horizon_days` (default `7`).
- **Mekanisme:**
  - Menggunakan **query SQL analitik nyata** menggabungkan tabel `rfq_history` dan `job_cards` dalam 30 hari terakhir.
  - Menghitung volume 7 hari terakhir vs rata-rata mingguan 30 hari (*velocity trend*) untuk memprediksi jumlah permintaan minggu depan dan klasifikasi `urgency` (`CRITICAL`, `HIGH`, `NORMAL`).
- **Output:** Daftar hotspot permintaan sparepart per zona (Doha, Industrial Area, Lusail, Al Wakrah, Al Rayyan) + rekomendasi stok untuk supplier.

### F5. Anti-Gaming Rules & Rule-Based v1 vs ML-Assisted v2 A/B Simulator (`POST /api/experiments/ab-test`)
- **Mekanisme:**
  - **Variant A (Rule-Based v1):** Menggunakan bobot heuristik tetap yang transparan.
  - **Variant B (ML-Assisted v2):** Melatih *Logistic Regression* ringan (pure Python gradient descent dengan L2 regularization — nol dependensi C++ berat!) pada tabel `historical_outcomes` di SQLite untuk memprediksi probabilitas *successful booking* (`P(convert)`), lalu menggabungkannya dengan aturan *fairness* & *anti-gaming*.
  - Membandingkan metrik bisnis antara Variant A dan Variant B pada *holdout validation set*: **Predicted Conversion Rate**, **Top-1 Match Quality**, **Avg Response Time (min)**, **Newcomer Exposure Rate (Fairness)**, dan **Gaming Suppression Rate**.

### F6. Interactive Founder Dashboard (`GET /`)
- Disajikan langsung oleh FastAPI (`app/static/index.html`) tanpa perlu build step Node.js terpisah.
- Desain *Clean Light Analytical UI* dengan 5 tab interaktif:
  1. **Garage Matcher** (dengan *weight sliders* + toggle Anti-Gaming + breakdown bar per bengkel).
  2. **Parts Priority** (simulasi rebutan 1 part langka oleh 5 bengkel + alokasi antrean).
  3. **Supplier & Scrap Ranker** (perbandingan OEM vs Aftermarket vs Scrap + deteksi penipuan harga murah palsu).
  4. **Demand Radar** (heatmap/tabel prediksi kebutuhan part per zona Qatar).
  5. **v1 vs v2 A/B Test** (jalankan eksperimen & lihat metrik peningkatan + kesimpulan bahasa non-teknis).

## 2. Kebutuhan Non-Fungsional
- **Zero Heavy Setup:** Cukup `pip install -r requirements.txt` lalu `uvicorn app.main:app --reload` (menggunakan `fastapi`, `uvicorn`, `pydantic`, `pytest`, `httpx` — semua ringan dan berjalan mulus di Windows/Linux/macOS).
- **Deterministic & Reproducible:** Seed database deterministik agar hasil test dan demo stabil.
- **Latency:** Semua endpoint ranking merespons `< 50ms` secara lokal.
- **Explainability:** 100% respons ranking menyertakan field `explanation` yang dapat langsung dibaca founder non-teknis.

## 3. Tech Stack
- **Language:** Python 3.11+
- **API & Web Server:** FastAPI + Uvicorn + Pydantic v2
- **Database:** SQLite (`sqlite3` built-in Python) dengan SQL query eksplisit (tanpa ORM berat agar kualitas SQL terlihat jelas oleh reviewer)
- **ML Scorer:** Pure-Python L2-Regularized Logistic Regression (mudah diaudit, zero native build error)
- **Frontend UI:** Lightweight Vanilla HTML + Tailwind CDN + Fetch API disajikan langsung oleh FastAPI
- **Testing:** `pytest` + `fastapi.testclient` (`httpx`)
