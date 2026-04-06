"""
Retail Analytics API — FastAPI application.
Run: uvicorn src.api.main:app --reload
Docs: http://localhost:8000/docs
"""

import time
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config.settings import settings
from src.api.routes import kpis, customers, products, inventory, ml, powerbi
from src.api.schemas.responses import HealthCheck

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info(f"🚀 Retail Analytics API starting — env={settings.ENVIRONMENT}")
    yield
    log.info("Shutting down …")


app = FastAPI(
    title="Retail Analytics API",
    description="""
## Retail Analytics Platform

End-to-end retail analytics API powering a 5-page Power BI dashboard.

### Features
- **KPIs** — revenue, orders, customers, returns
- **Customers** — RFM segments, churn risk, CLV
- **Products** — top performers, margin analysis
- **Inventory** — reorder alerts, safety stock
- **ML** — basket rules, demand forecasts
- **Power BI** — flat-table endpoints for direct BI consumption

### Authentication
All endpoints require `X-API-Key` header.  
Default dev key: `retail-demo-key-2024`

### Power BI Connection
```
Mode A (Web): GET /powerbi/sales?period_days=365  + X-API-Key header
Mode B (SQL):  localhost:5433 / retail_db / retail / retail
```
    """,
    version="1.0.0",
    lifespan=lifespan,
)

# ── Middleware ─────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Process-Time-Ms"] = str(elapsed)
    return response


# ── Routers ────────────────────────────────────────────────────────────────────

app.include_router(kpis.router,      prefix="/api/v1")
app.include_router(customers.router, prefix="/api/v1")
app.include_router(products.router,  prefix="/api/v1")
app.include_router(inventory.router, prefix="/api/v1")
app.include_router(ml.router,        prefix="/api/v1")
app.include_router(powerbi.router,   prefix="/api/v1")


# ── Health ─────────────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthCheck, tags=["Health"])
async def health():
    """Health check — no auth required."""
    from src.database.session import async_engine
    try:
        from sqlalchemy import text
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as e:
        db_status = f"error: {e}"

    return HealthCheck(
        status="ok",
        environment=settings.ENVIRONMENT,
        database=db_status,
    )


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "Retail Analytics API",
        "version": "1.0.0",
        "docs":    "/docs",
        "health":  "/health",
        "powerbi": {
            "sales":       "/api/v1/powerbi/sales",
            "customers":   "/api/v1/powerbi/customers",
            "products":    "/api/v1/powerbi/products",
            "inventory":   "/api/v1/powerbi/inventory",
            "basket_rules":"/api/v1/powerbi/basket_rules",
            "segments":    "/api/v1/powerbi/segments",
        },
    }
