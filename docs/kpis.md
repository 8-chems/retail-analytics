# KPI Definitions

## Revenue KPIs

| KPI | Formula | Notes |
|-----|---------|-------|
| Total Revenue | SUM(total_price) | Excludes returns |
| Total Orders | COUNT(DISTINCT invoice_no) | |
| Unique Customers | COUNT(DISTINCT customer_key) | |
| Avg Order Value | Total Revenue / Total Orders | |
| Revenue per Day | Total Revenue / Days in Period | |
| Return Rate % | Returns / (Sales + Returns) × 100 | By count |

## Customer KPIs (RFM)

| Metric | Definition |
|--------|-----------|
| Recency | Days since last purchase |
| Frequency | Count of distinct invoices |
| Monetary | Sum of total_price |
| RFM Score | 3-digit score: R×100 + F×10 + M (each 1–5) |
| CLV | monetary × frequency × 0.1 (simplified) |
| Churn Probability | recency_days / 365, clipped 0–1 |

## Segments

| Segment | Criteria |
|---------|---------|
| Champions | R≥4, F≥4 |
| Loyal Customers | R≥3, F≥3 |
| Recent Customers | R≥4, F<3 |
| At Risk | R<3, F≥4 |
| Potential Loyalist | R=3, F=2–3 |
| Lost | R≤2 |

## Inventory KPIs

| Metric | Formula |
|--------|---------|
| Reorder Point | avg_daily_demand × lead_time + safety_stock |
| Safety Stock | z × σ_demand × √(lead_time) |
| EOQ | √(2 × annual_demand × order_cost / holding_cost) |

- Service level z: 1.65 (95%)
- Default lead time: 7 days
- Default order cost: £25
- Holding rate: 25% of unit cost per year

## ML Metrics

| Model | Metric | Target |
|-------|--------|--------|
| K-Means | Silhouette Score | > 0.3 |
| Churn XGBoost | ROC-AUC | > 0.75 |
| Prophet | MAE | < 10 units/day |
| Apriori | Lift | > 1.2 |
