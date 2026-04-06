"""
ETL Pipeline — generates synthetic retail data and loads into star schema.
Idempotent: safe to re-run, uses ON CONFLICT DO UPDATE for all tables.
"""

import asyncio
import hashlib
import json
import logging
import os
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text

from src.config.settings import settings
from src.database.models import Base
from src.database.session import sync_engine, AsyncSessionLocal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DATA_DIR = Path("/app/data/raw")
SEED = 42
random.seed(SEED)
np.random.seed(SEED)

# ── 1. Generate synthetic data ────────────────────────────────────────────────

COUNTRIES = {
    "United Kingdom": "Europe", "Germany": "Europe", "France": "Europe",
    "Netherlands": "Europe", "Spain": "Europe", "Belgium": "Europe",
    "Switzerland": "Europe", "Australia": "Oceania", "USA": "North America",
    "Japan": "Asia",
}

PRODUCTS = [
    ("85123A", "WHITE HANGING HEART T-LIGHT HOLDER", 2.55),
    ("71053",  "WHITE METAL LANTERN", 3.39),
    ("84406B", "CREAM CUPID HEARTS COAT HANGER", 2.75),
    ("84029G", "KNITTED UNION FLAG HOT WATER BOTTLE", 3.39),
    ("84029E", "RED WOOLLY HOTTIE WHITE HEART", 3.39),
    ("22752",  "SET 7 BABUSHKA NESTING BOXES", 7.65),
    ("21730",  "GLASS STAR FROSTED T-LIGHT HOLDER", 4.25),
    ("22633",  "HAND WARMER UNION JACK", 1.85),
    ("22632",  "HAND WARMER RED POLKA DOT", 1.85),
    ("47566",  "PARTY BUNTING", 4.95),
    ("85099B", "JUMBO BAG RED RETROSPOT", 1.65),
    ("22745",  "POPPY'S PLAYHOUSE BEDROOM", 2.10),
    ("22748",  "POPPY'S PLAYHOUSE KITCHEN", 2.10),
    ("22749",  "POPPY'S PLAYHOUSE BATHROOM", 2.10),
    ("21212",  "PACK OF 72 RETROSPOT CAKE CASES", 0.55),
    ("23084",  "RABBIT NIGHT LIGHT", 1.89),
    ("22197",  "SMALL POPCORN HOLDER", 0.72),
    ("84879",  "ASSORTED COLOUR BIRD ORNAMENT", 1.69),
    ("22114",  "HOT WATER BOTTLE TEA AND SYMPATHY", 3.45),
    ("21977",  "PACK OF 60 PINK PAISLEY CAKE CASES", 0.55),
]


def generate_data(n_customers=500, n_days=730):
    log.info("Generating synthetic retail dataset …")
    start_date = date(2022, 1, 1)
    all_rows = []

    customer_ids = [f"C{i:05d}" for i in range(1, n_customers + 1)]
    customer_countries = {c: random.choice(list(COUNTRIES.keys())) for c in customer_ids}

    invoice_num = 536365
    for day_offset in range(n_days):
        current_date = start_date + timedelta(days=day_offset)
        if current_date.weekday() >= 6:  # skip Sundays
            continue

        # seasonal multiplier
        month = current_date.month
        seasonal = 1.0 + 0.4 * np.sin((month - 3) * np.pi / 6)
        n_invoices = max(1, int(random.gauss(15, 4) * seasonal))

        for _ in range(n_invoices):
            customer_id = random.choice(customer_ids)
            country = customer_countries[customer_id]
            is_return = random.random() < 0.03
            invoice_no = f"{'C' if is_return else ''}{invoice_num}"
            invoice_num += 1

            n_lines = random.randint(1, 8)
            products_in_invoice = random.sample(PRODUCTS, min(n_lines, len(PRODUCTS)))

            for stock_code, description, base_price in products_in_invoice:
                qty = random.randint(1, 12) if not is_return else -random.randint(1, 6)
                price = round(base_price * random.uniform(0.9, 1.1), 2)
                all_rows.append({
                    "InvoiceNo":    invoice_no,
                    "StockCode":    stock_code,
                    "Description":  description,
                    "Quantity":     qty,
                    "InvoiceDate":  datetime.combine(current_date, datetime.min.time()),
                    "UnitPrice":    price,
                    "CustomerID":   customer_id,
                    "Country":      country,
                })

    df = pd.DataFrame(all_rows)
    log.info(f"Generated {len(df):,} rows, {df['CustomerID'].nunique()} customers")
    return df


# ── 2. Schema creation ────────────────────────────────────────────────────────

def create_schema():
    log.info("Creating database schema …")
    Base.metadata.create_all(sync_engine)
    log.info("Schema ready.")


# ── 3. Load dimension tables ──────────────────────────────────────────────────

def load_dim_time(conn, df):
    dates = df["InvoiceDate"].dt.date.unique()
    rows = []
    for d in dates:
        dt = pd.Timestamp(d)
        rows.append({
            "date":        d,
            "day_of_week": dt.dayofweek,
            "day_name":    dt.day_name(),
            "week":        dt.isocalendar().week,
            "month":       dt.month,
            "month_name":  dt.month_name(),
            "quarter":     dt.quarter,
            "year":        dt.year,
            "is_weekend":  dt.dayofweek >= 5,
        })
    time_df = pd.DataFrame(rows)
    for _, row in time_df.iterrows():
        conn.execute(text("""
            INSERT INTO dim_time (date, day_of_week, day_name, week, month, month_name, quarter, year, is_weekend)
            VALUES (:date, :day_of_week, :day_name, :week, :month, :month_name, :quarter, :year, :is_weekend)
            ON CONFLICT (date) DO NOTHING
        """), row.to_dict())
    log.info(f"Loaded {len(rows)} time dimension rows")


def load_dim_country(conn, df):
    countries = df[["Country"]].drop_duplicates()
    for _, row in countries.iterrows():
        region = COUNTRIES.get(row["Country"], "Other")
        conn.execute(text("""
            INSERT INTO dim_country (country, region)
            VALUES (:country, :region)
            ON CONFLICT (country) DO NOTHING
        """), {"country": row["Country"], "region": region})
    log.info(f"Loaded {len(countries)} country dimension rows")


def load_dim_product(conn, df):
    products = df.groupby("StockCode").agg(
        description=("Description", "first"),
        unit_price=("UnitPrice", "median"),
    ).reset_index()
    for _, row in products.iterrows():
        cost = round(row["unit_price"] * 0.6, 2)
        conn.execute(text("""
            INSERT INTO dim_product (stock_code, description, unit_price, cost_price, reorder_point, safety_stock, current_stock)
            VALUES (:stock_code, :description, :unit_price, :cost_price, :reorder_point, :safety_stock, :current_stock)
            ON CONFLICT (stock_code) DO UPDATE SET
                description   = EXCLUDED.description,
                unit_price    = EXCLUDED.unit_price,
                updated_at    = now()
        """), {
            "stock_code":    row["StockCode"],
            "description":   row["description"],
            "unit_price":    row["unit_price"],
            "cost_price":    cost,
            "reorder_point": random.randint(20, 60),
            "safety_stock":  random.randint(10, 30),
            "current_stock": random.randint(0, 200),
        })
    log.info(f"Loaded {len(products)} product dimension rows")


def load_dim_customer(conn, df):
    today = df["InvoiceDate"].max().date()
    clean = df[(df["Quantity"] > 0) & (df["UnitPrice"] > 0)].copy()
    clean["TotalPrice"] = clean["Quantity"] * clean["UnitPrice"]

    rfm = clean.groupby("CustomerID").agg(
        recency=("InvoiceDate", lambda x: (today - x.max().date()).days),
        frequency=("InvoiceNo", "nunique"),
        monetary=("TotalPrice", "sum"),
        first_purchase=("InvoiceDate", "min"),
        country=("Country", "first"),
    ).reset_index()

    # RFM scoring
    for col, label in [("recency", "R"), ("frequency", "F"), ("monetary", "M")]:
        rfm[f"{label}_score"] = pd.qcut(
            rfm[col], q=5,
            labels=[5, 4, 3, 2, 1] if col == "recency" else [1, 2, 3, 4, 5],
            duplicates="drop"
        )

    rfm["rfm_score"] = rfm["R_score"].astype(str) + rfm["F_score"].astype(str) + rfm["M_score"].astype(str)
    rfm["clv"] = rfm["monetary"] * rfm["frequency"] * 0.1
    rfm["churn_prob"] = np.clip(rfm["recency"] / 365.0, 0, 1)

    def segment(row):
        r, f, m = int(str(row["rfm_score"])[0]), int(str(row["rfm_score"])[1]), int(str(row["rfm_score"])[2])
        if r >= 4 and f >= 4:
            return "Champions"
        elif r >= 3 and f >= 3:
            return "Loyal Customers"
        elif r >= 4:
            return "Recent Customers"
        elif f >= 4:
            return "At Risk"
        elif r <= 2:
            return "Lost"
        else:
            return "Potential Loyalist"

    rfm["segment"] = rfm.apply(segment, axis=1)

    for _, row in rfm.iterrows():
        conn.execute(text("""
            INSERT INTO dim_customer (customer_id, country, first_purchase_date, segment, clv,
                churn_probability, recency_days, frequency, monetary, rfm_score)
            VALUES (:customer_id, :country, :first_purchase_date, :segment, :clv,
                :churn_probability, :recency_days, :frequency, :monetary, :rfm_score)
            ON CONFLICT (customer_id) DO UPDATE SET
                segment           = EXCLUDED.segment,
                clv               = EXCLUDED.clv,
                churn_probability = EXCLUDED.churn_probability,
                recency_days      = EXCLUDED.recency_days,
                frequency         = EXCLUDED.frequency,
                monetary          = EXCLUDED.monetary,
                rfm_score         = EXCLUDED.rfm_score,
                updated_at        = now()
        """), {
            "customer_id":        row["CustomerID"],
            "country":            row["country"],
            "first_purchase_date": row["first_purchase"].date() if hasattr(row["first_purchase"], "date") else row["first_purchase"],
            "segment":            row["segment"],
            "clv":                round(row["clv"], 2),
            "churn_probability":  round(row["churn_prob"], 4),
            "recency_days":       int(row["recency"]),
            "frequency":          int(row["frequency"]),
            "monetary":           round(row["monetary"], 2),
            "rfm_score":          str(row["rfm_score"]),
        })
    log.info(f"Loaded {len(rfm)} customer dimension rows")


# ── 4. Load fact table ────────────────────────────────────────────────────────

def load_fact_sales(conn, df):
    # Build lookup maps
    time_map    = {r["date"]:    r["time_key"]    for r in conn.execute(text("SELECT time_key, date FROM dim_time")).mappings()}
    country_map = {r["country"]: r["country_key"] for r in conn.execute(text("SELECT country_key, country FROM dim_country")).mappings()}
    product_map = {r["stock_code"]: r["product_key"] for r in conn.execute(text("SELECT product_key, stock_code FROM dim_product")).mappings()}
    customer_map= {r["customer_id"]: r["customer_key"] for r in conn.execute(text("SELECT customer_key, customer_id FROM dim_customer")).mappings()}

    batch = []
    for _, row in df.iterrows():
        sale_id = hashlib.md5(f"{row['InvoiceNo']}{row['StockCode']}{row['InvoiceDate']}".encode()).hexdigest()
        row_date = row["InvoiceDate"].date() if hasattr(row["InvoiceDate"], "date") else row["InvoiceDate"]

        tk = time_map.get(row_date)
        ck = country_map.get(row["Country"])
        pk = product_map.get(row["StockCode"])
        uk = customer_map.get(row["CustomerID"])

        if not all([tk, ck, pk, uk]):
            continue

        batch.append({
            "sale_id":      sale_id,
            "customer_key": uk,
            "product_key":  pk,
            "time_key":     tk,
            "country_key":  ck,
            "invoice_no":   row["InvoiceNo"],
            "quantity":     int(row["Quantity"]),
            "unit_price":   float(row["UnitPrice"]),
            "total_price":  round(float(row["Quantity"]) * float(row["UnitPrice"]), 2),
            "is_return":    row["Quantity"] < 0,
        })

        if len(batch) >= 500:
            conn.execute(text("""
                INSERT INTO fact_sales (sale_id, customer_key, product_key, time_key, country_key,
                    invoice_no, quantity, unit_price, total_price, is_return)
                VALUES (:sale_id, :customer_key, :product_key, :time_key, :country_key,
                    :invoice_no, :quantity, :unit_price, :total_price, :is_return)
                ON CONFLICT (sale_id) DO UPDATE SET
                    total_price = EXCLUDED.total_price,
                    updated_at  = now()
            """), batch)
            batch = []

    if batch:
        conn.execute(text("""
            INSERT INTO fact_sales (sale_id, customer_key, product_key, time_key, country_key,
                invoice_no, quantity, unit_price, total_price, is_return)
            VALUES (:sale_id, :customer_key, :product_key, :time_key, :country_key,
                :invoice_no, :quantity, :unit_price, :total_price, :is_return)
            ON CONFLICT (sale_id) DO UPDATE SET
                total_price = EXCLUDED.total_price,
                updated_at  = now()
        """), batch)

    log.info(f"Loaded fact_sales rows")


# ── 5. Run basket analysis and save rules ─────────────────────────────────────

def load_basket_rules(conn):
    log.info("Running basket analysis …")
    try:
        from mlxtend.frequent_patterns import apriori, association_rules
        from mlxtend.preprocessing import TransactionEncoder

        rows = conn.execute(text("""
            SELECT f.invoice_no, p.stock_code
            FROM fact_sales f
            JOIN dim_product p ON f.product_key = p.product_key
            WHERE f.is_return = false
            LIMIT 50000
        """)).fetchall()

        baskets = {}
        for invoice_no, stock_code in rows:
            baskets.setdefault(invoice_no, set()).add(stock_code)

        transactions = [list(v) for v in baskets.values() if len(v) > 1]
        if len(transactions) < 10:
            log.warning("Not enough transactions for basket analysis")
            return

        te = TransactionEncoder()
        te_array = te.fit(transactions).transform(transactions)
        basket_df = pd.DataFrame(te_array, columns=te.columns_)

        frequent = apriori(basket_df, min_support=0.01, use_colnames=True)
        if frequent.empty:
            return
        rules = association_rules(frequent, metric="lift", min_threshold=1.2)
        rules = rules[rules["confidence"] >= 0.3].head(50)

        for _, rule in rules.iterrows():
            ant = ", ".join(sorted(rule["antecedents"]))
            con = ", ".join(sorted(rule["consequents"]))
            conn.execute(text("""
                INSERT INTO basket_rules (antecedent, consequent, support, confidence, lift)
                VALUES (:ant, :con, :support, :confidence, :lift)
                ON CONFLICT (antecedent, consequent) DO UPDATE SET
                    support    = EXCLUDED.support,
                    confidence = EXCLUDED.confidence,
                    lift       = EXCLUDED.lift
            """), {
                "ant": ant, "con": con,
                "support": round(float(rule["support"]), 4),
                "confidence": round(float(rule["confidence"]), 4),
                "lift": round(float(rule["lift"]), 4),
            })
        log.info(f"Loaded {len(rules)} basket rules")
    except Exception as e:
        log.warning(f"Basket analysis skipped: {e}")


# ── 6. Main runner ────────────────────────────────────────────────────────────

def run_etl():
    log.info("=== Starting ETL Pipeline ===")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = DATA_DIR / "online_retail.csv"

    if not csv_path.exists():
        df = generate_data()
        df.to_csv(csv_path, index=False)
        # Write metadata
        sha256 = hashlib.sha256(csv_path.read_bytes()).hexdigest()
        meta = {"sha256": sha256, "download_date": str(date.today()), "rows": len(df)}
        (DATA_DIR / "metadata.json").write_text(json.dumps(meta, indent=2))
        log.info(f"Saved dataset to {csv_path}")
    else:
        log.info(f"Dataset already exists at {csv_path}")
        df = pd.read_csv(csv_path, parse_dates=["InvoiceDate"])

    create_schema()

    with sync_engine.begin() as conn:
        load_dim_time(conn, df)
        load_dim_country(conn, df)
        load_dim_product(conn, df)
        load_dim_customer(conn, df)
        load_fact_sales(conn, df)
        load_basket_rules(conn)

    log.info("=== ETL Pipeline complete ===")


if __name__ == "__main__":
    run_etl()
