# Retail Analytics Platform

> End-to-end retail analytics: FastAPI · PostgreSQL · Python ML · Power BI

A production-grade retail analytics system with a star-schema data warehouse,
idempotent ETL pipeline, five ML models, a 17-endpoint REST API, and a Power BI
dashboard — all running in a single `docker compose up --build`.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    docker-compose.yml                        │
│                                                             │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌───────┐ │
│  │  ETL     │───▶│  API     │    │  MLflow  │    │  DB   │ │
│  │ (Python) │    │(FastAPI) │    │  :5001   │    │ PG 16 │ │
│  │          │    │  :8000   │    │          │    │ :5433 │ │
│  └──────────┘    └──────────┘    └──────────┘    └───────┘ │
└─────────────────────────────────────────────────────────────┘
         │                 │
   Power BI           Swagger UI
   Mode A (API)       /docs
   Mode B (SQL)
```

---

## Quick Start

```bash
git clone <repo>
cd retail-analytics
cp .env.example .env          # already filled with dev defaults

docker compose up --build
```

| Service | URL | Notes |
|---------|-----|-------|
| API + Swagger | http://localhost:8000/docs | API key: `retail-demo-key-2024` |
| MLflow UI | http://localhost:5001 | Experiment tracking |
| PostgreSQL | localhost:5433 | User/pass: retail/retail |

The ETL container runs automatically on startup, generates ~50,000 synthetic
retail transactions, builds the star schema, and computes RFM + basket rules.
First run takes ~2 minutes. Subsequent runs are instant (idempotent upserts).

---

## Project Structure

```
retail-analytics/
├── src/
│   ├── config/settings.py          Pydantic BaseSettings
│   ├── database/
│   │   ├── models.py               SQLAlchemy ORM — star schema
│   │   └── session.py              Async + sync engines
│   ├── etl/pipeline.py             Idempotent upsert ETL
│   ├── features/engineering.py     RFM, date, price features
│   ├── models/
│   │   ├── segmentation.py         K-Means + MLflow
│   │   ├── basket.py               Apriori + MLflow
│   │   ├── forecasting.py          Prophet + MLflow
│   │   └── churn.py                XGBoost + MLflow
│   ├── optimization/
│   │   ├── pricing.py              Elasticity + revenue simulation
│   │   └── inventory.py            ROP, safety stock, EOQ
│   ├── services/kpi_service.py     All KPI SQL queries
│   └── api/
│       ├── main.py                 FastAPI app + middleware
│       ├── auth.py                 API key auth
│       └── routes/
│           ├── kpis.py             /api/v1/kpis/*
│           ├── customers.py        /api/v1/customers/*
│           ├── products.py         /api/v1/products/*
│           ├── inventory.py        /api/v1/inventory/*
│           ├── ml.py               /api/v1/ml/*
│           └── powerbi.py          /api/v1/powerbi/*
├── docs/
│   ├── architecture.md
│   ├── kpis.md
│   └── powerbi_setup.md
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

---

## API Endpoints

All endpoints require header: `X-API-Key: retail-demo-key-2024`

### KPIs
```
GET /api/v1/kpis/revenue?days=90         Overall revenue summary
GET /api/v1/kpis/revenue/trend?days=90   Daily revenue trend
GET /api/v1/kpis/revenue/by-country      Country breakdown
GET /api/v1/kpis/returns?days=90         Return rate & value
```

### Customers
```
GET /api/v1/customers/segments           RFM segment stats
GET /api/v1/customers/churn-risk         High churn-risk customers
```

### Products & Inventory
```
GET /api/v1/products/top?days=90&limit=20  Top products by revenue
GET /api/v1/inventory/alerts               Products below reorder point
```

### ML
```
GET /api/v1/ml/basket-rules?min_lift=1.2  Association rules
GET /api/v1/ml/forecasts?stock_code=...   Demand forecasts
```

### Power BI (flat tables — zero Power Query transformation needed)
```
GET /api/v1/powerbi/sales?period_days=365
GET /api/v1/powerbi/customers
GET /api/v1/powerbi/products
GET /api/v1/powerbi/inventory
GET /api/v1/powerbi/basket_rules
GET /api/v1/powerbi/segments
```

---

## Power BI Connection

Two modes — switch with a single Power Query parameter. See [docs/powerbi_setup.md](docs/powerbi_setup.md).

**Mode A — Web API (recommended)**
```
URL:    http://localhost:8000/api/v1/powerbi/sales?period_days=365
Header: X-API-Key = retail-demo-key-2024
```

**Mode B — Direct PostgreSQL (fallback)**
```
Server:   localhost:5433
Database: retail_db
User:     retail / retail
```

---

## ML Models

| Model | Purpose | Logged to MLflow |
|-------|---------|-----------------|
| K-Means (k=6) | Customer segmentation on RFM | ✅ inertia, silhouette |
| Apriori | Market basket — lift > 1.2 | ✅ itemsets, rules |
| Prophet | 30-day demand forecast per product | ✅ MAE |
| XGBoost | Churn binary classifier | ✅ ROC-AUC, precision, recall |

---

## Star Schema

```
dim_time ──┐
           ├── fact_sales ──── dim_product
dim_country┘        │
                    └──────── dim_customer
```

Supporting tables: `basket_rules`, `forecasts`

---

## Development

```bash
# Install dev dependencies
pip install -r requirements-dev.txt

# Run tests (requires running DB)
pytest src/tests/ -v

# Lint
ruff check src/
black --check src/
```

---

## What This Demonstrates

- **Data engineering**: idempotent ETL, star schema, dimensional modelling
- **ML engineering**: four models tracked in MLflow with metrics + artefacts
- **API design**: FastAPI with auth, versioning, Pydantic v2 validation, CORS
- **BI integration**: purpose-built flat-table endpoints for Power BI consumption
- **DevOps**: fully Dockerised, one-command startup, health checks
- **Production patterns**: async DB sessions, middleware, error handling
