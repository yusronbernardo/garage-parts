# 04 — Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    GARAGES ||--o{ JOB_CARDS : "completes"
    GARAGES ||--o{ PART_REQUESTS : "requests"
    GARAGES ||--o{ HISTORICAL_OUTCOMES : "receives"
    PARTS_CATALOG ||--o{ PART_REQUESTS : "requested_in"
    PARTS_CATALOG ||--o{ SUPPLIER_QUOTES : "quoted_for"
    PARTS_CATALOG ||--o{ RFQ_HISTORY : "demanded_in"
    SUPPLIERS ||--o{ SUPPLIER_QUOTES : "submits"

    GARAGES {
        string id PK
        string name
        string zone "Doha|Industrial Area|Lusail|Al Wakrah|Al Rayyan"
        float lat
        float lng
        string specialties_csv "Toyota,Lexus,Nissan,..."
        string plan_tier "starter|pro|enterprise"
        float base_labor_qar
        float rating_avg "0.0..5.0"
        int rating_count
        float avg_response_min
        float completion_rate "0.0..1.0"
        float ghost_rate "0.0..1.0"
        int available_slots
        int max_slots
        int verified_newcomer "0 or 1"
        int is_spam_flagged "0 or 1"
    }

    PARTS_CATALOG {
        string sku PK
        string name
        string vehicle_make
        string vehicle_model
        float median_price_qar
        int stock_qty
        float stock_confidence "0.0..1.0"
        string warehouse_zone
        float warehouse_lat
        float warehouse_lng
    }

    SUPPLIERS {
        string id PK
        string name
        string supplier_type "oem_dealer|aftermarket|scrap_warehouse"
        string zone
        float reliability_score "0.0..1.0"
        float fulfillment_rate "0.0..1.0"
        int spam_strikes
    }

    SUPPLIER_QUOTES {
        string id PK
        string rfq_id
        string part_sku FK
        string supplier_id FK
        float price_qar
        float delivery_hours
        string condition "oem|aftermarket|scrap"
        int warranty_months
        int is_duplicate_listing "0 or 1"
        string created_at
    }

    PART_REQUESTS {
        string id PK
        string part_sku FK
        string garage_id FK
        float garage_response_min
        string requested_at
    }

    RFQ_HISTORY {
        string id PK
        string part_sku FK
        string zone
        string vehicle_make
        int quantity
        string created_at
    }

    JOB_CARDS {
        string id PK
        string garage_id FK
        string vehicle_make
        string part_sku
        string zone
        string status "completed|cancelled|ghosted"
        string created_at
    }

    HISTORICAL_OUTCOMES {
        string id PK
        string garage_id FK
        float distance_km
        float price_ratio
        float specialty_match
        float rating_bayesian
        float response_min
        float completion_rate
        int is_gaming_suspect "0 or 1"
        int converted "0 or 1"
    }
```

## Constraint & Index Penting
1. `CHECK` constraints pada nilai rate (`0.0 <= completion_rate <= 1.0`, `0.0 <= stock_confidence <= 1.0`) untuk menjaga integritas fitur algoritma.
2. Index pada `rfq_history(zone, created_at, part_sku)` dan `job_cards(zone, created_at, part_sku)` agar query SQL **Demand Radar** tetap cepat.
3. Index pada `supplier_quotes(rfq_id, part_sku)` untuk deduplikasi spam listing dan perhitungan median harga pasar.
