# 02 — User Flow & System Flow

## 1. End-to-End Marketplace Algorithm Flow

```mermaid
flowchart TD
    A[Car Owner / Garage Request via WhatsApp-First Flow] --> B{Request Type}

    B -->|Repair Request| C[Garage Matching Engine]
    C --> C1[SQL: Fetch Active Garages & Historical Metrics]
    C1 --> C2[Feature Scoring: Distance, Price, Specialty, Availability, Bayesian Rating, Speed]
    C2 --> C3[Apply Cold-Start Boost & Anti-Gaming Penalties]
    C3 --> C4[Return Ranked Garages + Plain-English Explanation]

    B -->|Scarce Part Contention| D[Parts Priority Allocator]
    D --> D1[SQL: Fetch Competing Garages & Part Stock Confidence]
    D1 --> D2[Score: Plan Tier, Response Time, Completion Rate, Distance, Stock Confidence]
    D2 --> D3[Apply Fairness Cap & Anti-Gaming Filter]
    D3 --> D4[Return Ordered Allocation Queue + Winner Reason]

    B -->|Parts RFQ Quotes| E[Supplier & Scrap Ranker]
    E --> E1[SQL: Fetch Quotes + Median Market Price]
    E1 --> E2[Anti-Gaming Check: Fake Lowball / Spam / Ghosting]
    E2 --> E3[Score: Price, Delivery ETA, Condition, Warranty, Seller Reliability]
    E3 --> E4[Return Ranked Quotes + Penalty Flags]

    B -->|Inventory Planning| F[Demand Radar SQL + Forecast]
    F --> F1[SQL: Aggregate RFQs + Job Cards by Zone, Part, Vehicle Make]
    F1 --> F2[Compute 7d/30d Velocity & Predicted Shortage Risk]
    F2 --> F3[Return Top Predicted Hotspots by Zone]
```

## 2. Rule-Based v1 → ML-Assisted v2 & A/B Experiment Flow

```mermaid
sequenceDiagram
    participant U as Founder / Evaluator (Browser UI)
    participant API as FastAPI Server
    participant DB as SQLite Database
    participant EXP as A/B Experiment Engine

    U->>API: POST /api/experiments/ab-test (trafficSplit, scenarioCount)
    API->>DB: Load historical_interactions (quotes, bookings, cancellations)
    API->>EXP: Fit Lightweight Logistic Scorer (v2) on historical conversions
    EXP->>EXP: Replay test requests through Variant A (Rule-Based v1) vs Variant B (ML v2)
    EXP-->>API: Return Conversion Rate, Avg Response Time, Fairness (Gini), Fraud Caught %
    API-->>U: Render Side-by-Side Comparison + Plain-English Takeaway
```

## 3. State & Edge Cases Penting

| Skenario / Edge Case | Penanganan Sistem |
| :--- | :--- |
| **Cold Start (Bengkel/Supplier Baru, 0–4 review)** | Rating dihitung pakai **Bayesian Average** (`(v*R + m*C)/(v+m)`) agar 1 review bintang 5 tidak mengalahkan bengkel mapan, sekaligus diberi **verified newcomer exploration boost** kecil (+0.05) supaya tetap mendapat *lead* pertama. |
| **Fake Lowball Quote (Harga terlalu murah tak masuk akal)** | Jika harga quote `< 45%` dari median harga pasar part tersebut, `anti_gaming.py` menandai `SUSPECT_LOWBALL`, menerapkan penalti skor berat (`-0.35`), dan menampilkan peringatan jelas di UI. |
| **Spam / Duplicate Listing oleh Supplier yang Sama** | Jika satu supplier mengirim > 1 listing duplikat untuk RFQ yang sama, hanya 1 penawaran terbaik yang dipertahankan dan reputasi spam terkena penalti (`-0.25`). |
| **High Ghosting / Cancellation Garage** | Bengkel dengan `completion_rate < 0.65` atau `ghost_rate > 0.25` otomatis terkena *demotion penalty* meskipun rating lamanya tinggi atau paket langganannya tinggi. |
| **Tidak Ada Bengkel yang Spesialis Merek Mobil Tersebut** | Sistem tetap mengembalikan bengkel *generalist* terbaik dengan penanda `specialty_match = partial` (tidak pernah mengembalikan list kosong jika masih ada bengkel aktif). |
| **Stok Sparepart Kritis (`stock_confidence < 0.4`)** | Parts Priority Allocator memberi peringatan *low stock confidence* dan memprioritaskan bengkel dengan respon tercepat agar alokasi tidak macet. |
| **Input Tidak Valid (Koordinat / Bobot Negatif)** | FastAPI + Pydantic memvalidasi seluruh request dan mengembalikan `422 Unprocessable Entity` dengan detail field yang bermasalah. |
