# Architecture

## Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    docker-compose.yml                        │
│                                                             │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌───────┐ │
│  │  ETL     │    │  API     │    │  MLflow  │    │  DB   │ │
│  │ (Python) │───▶│(FastAPI) │    │  :5001   │    │ PG16  │ │
│  │          │    │  :8000   │    │          │    │ :5433 │ │
│  └──────────┘    └──────────┘    └──────────┘    └───────┘ │
│       │                │                │             ▲     │
│       └────────────────┴────────────────┴─────────────┘     │
└─────────────────────────────────────────────────────────────┘
                          │
          ┌───────────────┴───────────────┐
          │                               │
   ┌──────▼──────┐                 ┌──────▼──────┐
   │  Power BI   │                 │  Swagger UI  │
   │  Mode A     │                 │  /docs       │
   │  Web API    │                 └─────────────┘
   │  :8000      │
   └──────┬──────┘
          │ Mode B fallback
   ┌──────▼──────┐
   │  Power BI   │
   │  Direct PG  │
   │  :5433      │
   └─────────────┘
```

## Data Flow

```
CSV / Generated Data
       │
       ▼
   ETL Pipeline (idempotent upsert)
       │
       ├── dim_time
       ├── dim_country
       ├── dim_product
       ├── dim_customer  ← RFM computed here
       ├── fact_sales
       └── basket_rules  ← Apriori computed here
             │
             ▼
       PostgreSQL 16 (star schema)
             │
       ┌─────┴──────┐
       │            │
   FastAPI       Power BI
   REST API      Direct SQL
```

## Star Schema

```
                    ┌─────────────┐
                    │  dim_time   │
                    │  time_key   │
                    └──────┬──────┘
                           │
┌──────────────┐    ┌──────▼──────┐    ┌──────────────┐
│ dim_customer │    │ fact_sales  │    │ dim_product  │
│ customer_key ├────┤ sale_id     ├────┤ product_key  │
│ rfm_score    │    │ customer_key│    │ stock_code   │
│ segment      │    │ product_key │    │ reorder_point│
│ clv          │    │ time_key    │    └──────────────┘
│ churn_prob   │    │ country_key │
└──────────────┘    │ quantity    │    ┌──────────────┐
                    │ unit_price  ├────┤ dim_country  │
                    │ total_price │    │ country_key  │
                    │ is_return   │    │ region       │
                    └─────────────┘    └──────────────┘
```

## API Endpoints (15 total)

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| GET | /api/v1/kpis/revenue | Revenue KPIs |
| GET | /api/v1/kpis/revenue/trend | Daily trend |
| GET | /api/v1/kpis/revenue/by-country | Country breakdown |
| GET | /api/v1/kpis/returns | Return rate |
| GET | /api/v1/customers/segments | RFM segments |
| GET | /api/v1/customers/churn-risk | At-risk customers |
| GET | /api/v1/products/top | Top products |
| GET | /api/v1/inventory/alerts | Stock alerts |
| GET | /api/v1/ml/basket-rules | Association rules |
| GET | /api/v1/ml/forecasts | Demand forecasts |
| GET | /api/v1/powerbi/sales | PBI flat sales table |
| GET | /api/v1/powerbi/customers | PBI flat customers |
| GET | /api/v1/powerbi/products | PBI flat products |
| GET | /api/v1/powerbi/inventory | PBI inventory alerts |
| GET | /api/v1/powerbi/basket_rules | PBI basket rules |
| GET | /api/v1/powerbi/segments | PBI segment summary |
