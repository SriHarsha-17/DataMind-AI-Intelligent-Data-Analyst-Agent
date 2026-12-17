"""
Evaluation script for DataMind AI on 10 analytical questions over
sample_datasets/retail_sales_synthetic.csv.

Computes independent Pandas ground truth, then (when MySQL & NVIDIA NIM are configured)
runs the live LangGraph AI Analyst pipeline and measures:
- SQL execution success rate
- Answer accuracy
- Average response time
"""

from pathlib import Path
import sys
import time
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))


def compute_ground_truth(csv_path: Path) -> list[dict]:
    df = pd.read_csv(csv_path)
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["month"] = df["order_date"].dt.strftime("%Y-%m")

    top_product = df.groupby("product_name")["revenue"].sum().idxmax()
    top_region = df.groupby("region")["revenue"].sum().idxmax()
    lowest_category = df.groupby("category")["revenue"].sum().idxmin()
    top_5_products = list(
        df.groupby("product_name")["revenue"].sum().sort_values(ascending=False).head(5).index
    )
    monthly_rev = df.groupby("month")["revenue"].sum().to_dict()

    return [
        {
            "id": 1,
            "question": "What is the total revenue?",
            "expected": round(float(df["revenue"].sum()), 2),
            "check": lambda rows: any(
                abs(float(v) - round(float(df["revenue"].sum()), 2)) < 1.0
                for v in rows[0].values()
                if isinstance(v, (int, float))
            )
            if rows
            else False,
        },
        {
            "id": 2,
            "question": "Which product generated the highest sales?",
            "expected": top_product,
            "check": lambda rows: top_product.lower() in str(rows[0]).lower() if rows else False,
        },
        {
            "id": 3,
            "question": "Show the top five products by revenue.",
            "expected": top_5_products,
            "check": lambda rows: len(rows) == 5 and top_product.lower() in str(rows[0]).lower(),
        },
        {
            "id": 4,
            "question": "What is the average order value (average revenue)?",
            "expected": round(float(df["revenue"].mean()), 2),
            "check": lambda rows: any(
                abs(float(v) - round(float(df["revenue"].mean()), 2)) < 0.5
                for v in rows[0].values()
                if isinstance(v, (int, float))
            )
            if rows
            else False,
        },
        {
            "id": 5,
            "question": "Which region has the highest revenue?",
            "expected": top_region,
            "check": lambda rows: top_region.lower() in str(rows[0]).lower() if rows else False,
        },
        {
            "id": 6,
            "question": "Show monthly sales trends.",
            "expected": f"{len(monthly_rev)} months",
            "check": lambda rows: len(rows) == len(monthly_rev),
        },
        {
            "id": 7,
            "question": "How many unique customers are there?",
            "expected": int(df["customer_id"].nunique()),
            "check": lambda rows: any(
                int(round(float(v))) == int(df["customer_id"].nunique())
                for v in rows[0].values()
                if isinstance(v, (int, float))
            )
            if rows
            else False,
        },
        {
            "id": 8,
            "question": "Which category has the lowest sales?",
            "expected": lowest_category,
            "check": lambda rows: lowest_category.lower() in str(rows[0]).lower() if rows else False,
        },
        {
            "id": 9,
            "question": "Compare total revenue across different regions.",
            "expected": "4 regions (excluding nulls)",
            "check": lambda rows: len(rows) >= 4,
        },
        {
            "id": 10,
            "question": "What is the total profit across all orders?",
            "expected": round(float(df["profit"].sum()), 2),
            "check": lambda rows: any(
                abs(float(v) - round(float(df["profit"].sum()), 2)) < 1.0
                for v in rows[0].values()
                if isinstance(v, (int, float))
            )
            if rows
            else False,
        },
    ]


def run_evaluation() -> None:
    csv_path = ROOT / "sample_datasets" / "retail_sales_synthetic.csv"
    cases = compute_ground_truth(csv_path)
    print(f"Loaded {len(cases)} benchmark questions with Pandas ground truth:")
    for c in cases:
        print(f"  Q{c['id']}: {c['question']} -> Expected: {c['expected']}")

    # Attempt live execution if MySQL and NVIDIA NIM are configured
    try:
        from app.database import check_mysql_connection, get_session_factory
        from app.main import check_llm_connection
        from app.services import dataset_service, analysis_service

        mysql_st = check_mysql_connection()
        llm_st = check_llm_connection()
        if not mysql_st["connected"] or not llm_st.connected:
            print("\nLive evaluation skipped: MySQL or NVIDIA NIM is not connected.")
            print("MySQL:", mysql_st.get("error"))
            print("NVIDIA NIM:", llm_st.error)
            return

        db = get_session_factory()()
        try:
            ds = dataset_service.ingest_dataset(
                db,
                filename="retail_sales_synthetic.csv",
                file_bytes=csv_path.read_bytes(),
                dataset_name="Eval Retail Sales",
            )
            success_exec = 0
            accurate = 0
            latencies = []

            print("\nRunning live LangGraph + NVIDIA Nemotron 3.5 + MySQL evaluation:")
            for c in cases:
                t0 = time.perf_counter()
                res = analysis_service.run_analysis(db, ds.id, c["question"])
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                latencies.append(elapsed_ms)

                exec_ok = res["status"] == "success"
                if exec_ok:
                    success_exec += 1
                ans_ok = exec_ok and c["check"](res["result_rows"])
                if ans_ok:
                    accurate += 1
                print(
                    f"  Q{c['id']}: exec={'OK' if exec_ok else 'FAIL'} | "
                    f"accurate={'PASS' if ans_ok else 'FAIL'} | "
                    f"retries={res['retry_count']} | {elapsed_ms} ms"
                )

            avg_ms = sum(latencies) / len(latencies)
            print(
                f"\nSummary: SQL Exec Success={success_exec}/{len(cases)} "
                f"({success_exec * 10}%), Accuracy={accurate}/{len(cases)} ({accurate * 10}%), "
                f"Avg Latency={avg_ms:.0f} ms"
            )
            dataset_service.delete_dataset(db, ds.id)
        finally:
            db.close()
    except Exception as exc:
        print(f"\nEvaluation could not run live: {exc}")


if __name__ == "__main__":
    run_evaluation()
