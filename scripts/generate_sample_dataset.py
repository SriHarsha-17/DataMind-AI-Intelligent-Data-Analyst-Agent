"""
Reproducible synthetic retail sales dataset generator for DataMind AI.

Creates ~1,000 mathematically consistent retail sales records (including a small
number of intentional missing values and duplicate rows to demonstrate data cleaning).
Clearly labeled as synthetic data.
"""

from pathlib import Path
import random
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

SEED = 42

PRODUCTS = [
    ("Wireless Mouse Pro", "Electronics", 29.99, 14.50),
    ("Mechanical Keyboard", "Electronics", 89.99, 44.00),
    ("USB-C Hub 7-in-1", "Electronics", 49.99, 21.00),
    ("27-inch 4K Monitor", "Electronics", 349.99, 215.00),
    ("Noise-Canceling Headphones", "Electronics", 179.99, 92.00),
    ("Ergonomic Office Chair", "Furniture", 249.99, 138.00),
    ("Standing Desk Converter", "Furniture", 189.99, 102.00),
    ("LED Desk Lamp", "Furniture", 39.99, 17.50),
    ("Laptop Stand Aluminum", "Accessories", 34.99, 13.00),
    ("Webcam HD 1080p", "Accessories", 59.99, 26.00),
    ("Notebook Hardcover Set", "Office Supplies", 19.99, 6.50),
    ("Gel Pen Pack (12x)", "Office Supplies", 12.99, 4.20),
]

REGIONS = ["North", "South", "East", "West"]
REGION_WEIGHTS = [0.30, 0.24, 0.26, 0.20]


def generate_retail_sales(output_path: Path, n_base_records: int = 990) -> pd.DataFrame:
    random.seed(SEED)
    np.random.seed(SEED)

    start_date = datetime(2025, 1, 1)
    rows = []

    for i in range(1, n_base_records + 1):
        product_name, category, unit_price, unit_cost = random.choice(PRODUCTS)
        region = random.choices(REGIONS, weights=REGION_WEIGHTS, k=1)[0]
        order_date = (start_date + timedelta(days=random.randint(0, 364))).strftime("%Y-%m-%d")
        customer_id = f"CUST-{random.randint(1001, 1250)}"
        quantity = int(np.random.choice([1, 2, 3, 4, 5], p=[0.42, 0.28, 0.16, 0.09, 0.05]))

        revenue = round(quantity * unit_price, 2)
        cost = round(quantity * unit_cost, 2)
        profit = round(revenue - cost, 2)

        rows.append(
            {
                "order_id": f"ORD-{10000 + i}",
                "order_date": order_date,
                "customer_id": customer_id,
                "product_name": product_name,
                "category": category,
                "region": region,
                "quantity": quantity,
                "unit_price": unit_price,
                "revenue": revenue,
                "cost": cost,
                "profit": profit,
            }
        )

    df = pd.DataFrame(rows)

    # Inject a small, deterministic number of missing values for data cleaning demos
    missing_region_indices = [14, 88, 215, 410, 620, 812]
    missing_cost_indices = [33, 199, 505, 742]
    missing_qty_indices = [72, 360]

    df.loc[missing_region_indices, "region"] = None
    df.loc[missing_cost_indices, "cost"] = np.nan
    df.loc[missing_qty_indices, "quantity"] = np.nan

    # Add 10 exact duplicate rows (total = 1,000 rows)
    duplicates = df.iloc[0:10].copy()
    df = pd.concat([df, duplicates], ignore_index=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    out = root / "sample_datasets" / "retail_sales_synthetic.csv"
    df = generate_retail_sales(out)
    print(f"Generated synthetic dataset at {out} with shape {df.shape}")
    print(f"Missing values:\n{df.isna().sum()}")
    print(f"Duplicate rows: {df.duplicated().sum()}")
