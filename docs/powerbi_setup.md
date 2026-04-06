# Power BI Setup Guide

## Prerequisites

- Power BI Desktop (free download from Microsoft)
- The stack running: `docker compose up --build`
- API key: `retail-demo-key-2024` (from `.env`)

---

## Mode A — Web API Connector (Recommended)

This mode hits the FastAPI `/powerbi/*` endpoints. No database driver needed.

### Step 1 — Connect to Sales table

1. Open Power BI Desktop
2. **Home → Get Data → Web**
3. Select **Advanced**
4. URL: `http://localhost:8000/api/v1/powerbi/sales?period_days=365`
5. Add HTTP header:
   - Header: `X-API-Key`
   - Value: `retail-demo-key-2024`
6. Click OK → Power Query opens
7. Click **"To Table"** → expand columns → **Close & Apply**

### Step 2 — Add remaining tables

Repeat for each endpoint:

| Table Name | URL |
|-----------|-----|
| `Sales` | `/api/v1/powerbi/sales?period_days=365` |
| `Customers` | `/api/v1/powerbi/customers` |
| `Products` | `/api/v1/powerbi/products` |
| `Inventory` | `/api/v1/powerbi/inventory` |
| `BasketRules` | `/api/v1/powerbi/basket_rules` |
| `Segments` | `/api/v1/powerbi/segments` |

### Step 3 — Create a Connection Mode parameter

In Power Query Editor → **Manage Parameters → New Parameter**:
- Name: `CONNECTION_MODE`
- Type: Text
- Default: `API`

Then wrap each query:
```powerquery
if CONNECTION_MODE = "API"
then Web.Contents("http://localhost:8000/api/v1/powerbi/sales", [
    Headers=[#"X-API-Key"="retail-demo-key-2024"]
])
else PostgreSQL.Database("localhost:5433", "retail_db", [Query="SELECT ..."])
```

---

## Mode B — Direct PostgreSQL (Fallback)

Use when Power BI Service (cloud) can't reach localhost.

1. **Home → Get Data → PostgreSQL database**
2. Server: `localhost`
3. Port: `5433`
4. Database: `retail_db`
5. Username: `retail`
6. Password: `retail`
7. Select tables from the star schema

---

## Suggested Dashboard Pages

### Page 1 — Executive Overview
- Revenue card, Orders card, Avg Order Value card
- Revenue trend line chart (by day)
- Revenue by country map visual
- Return rate gauge

### Page 2 — Customer Intelligence
- Segment donut chart (count by segment)
- CLV by segment bar chart
- Churn risk scatter (recency vs CLV, colour by churn probability)
- Top 10 customers by CLV table

### Page 3 — Product Performance
- Top 20 products by revenue bar chart
- Revenue vs Units Sold scatter
- Gross margin % by product
- Stock status matrix

### Page 4 — Inventory Management
- Stock status KPI cards (OK / Reorder / Critical / Out of Stock counts)
- Products needing reorder table
- Current stock vs reorder point bar chart

### Page 5 — ML Insights
- Top association rules table (antecedent → consequent, lift, confidence)
- Lift distribution histogram
- Demand forecast line chart (actual vs predicted)

---

## Refresh Schedule

In Power BI Desktop: **Home → Transform Data → Data Source Settings**
- For Mode A: set refresh to match your ETL schedule
- Recommended: run ETL daily, refresh Power BI daily

For Power BI Service (cloud publishing), use a data gateway or switch to Mode B with a cloud-accessible database.
