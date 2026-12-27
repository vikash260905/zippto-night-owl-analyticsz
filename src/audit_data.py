import json
from pathlib import Path
import pandas as pd
import numpy as np

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

def main():
    print("=" * 80)
    print("ZIPPTO NIGHT OWL DATASET — COMPLETE DATA AUDIT")
    print("=" * 80)

    files = ["orders.csv", "customers.csv", "stores.csv", "riders.csv", "experiment_assignment.csv"]
    dfs = {}
    for f in files:
        p = RAW / f
        df = pd.read_csv(p)
        dfs[f] = df
        print(f"\n--- {f} --- shape={df.shape}")
        print("Columns & dtypes:")
        for c in df.columns:
            print(f"  {c}: {df[c].dtype} | nulls={df[c].isna().sum()} | nunique={df[c].nunique(dropna=True)}")
        print("Head(3):")
        print(df.head(3).to_string())

    orders = dfs["orders.csv"]
    customers = dfs["customers.csv"]
    stores = dfs["stores.csv"]
    riders = dfs["riders.csv"]
    exp = dfs["experiment_assignment.csv"]

    print("\n" + "=" * 80)
    print("DEEP AUDIT: orders.csv")
    print("=" * 80)

    # Check exact duplicate rows
    exact_dups = orders.duplicated(keep="first").sum()
    print(f"Exact full-row duplicates (keep=first): {exact_dups}")
    print(f"Total rows involved in exact duplicates (keep=False): {orders.duplicated(keep=False).sum()}")

    # Check duplicate order_id
    dup_oid = orders.duplicated(subset=["order_id"], keep="first").sum()
    print(f"Duplicate order_id (keep=first): {dup_oid}")
    if "status" in orders.columns:
        print("\nstatus value counts:")
        print(orders["status"].value_counts(dropna=False).to_string())
        print("\nDuplicate (order_id, status) (keep=first):", orders.duplicated(subset=["order_id", "status"], keep="first").sum())

        # Check relationship between duplicate order_ids and status
        oid_counts = orders.groupby("order_id")["status"].apply(lambda s: tuple(sorted(s.astype(str)))).value_counts()
        print("\norder_id status-combo counts (top 15):")
        print(oid_counts.head(15).to_string())

    # Check categorical columns
    for col in orders.columns:
        if orders[col].dtype == "object" or orders[col].dtype.name == "str" or orders[col].nunique() <= 40:
            if col not in ["order_id", "customer_id", "rider_id", "created_at", "order_ts", "placed_at", "delivered_at", "timestamp", "order_time"]:
                print(f"\nValue counts for '{col}' (nunique={orders[col].nunique(dropna=False)}):")
                print(orders[col].value_counts(dropna=False).head(30).to_string())

    # Check numeric columns summary
    print("\nNumeric summary:")
    print(orders.select_dtypes(include=[np.number]).describe(percentiles=[0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).to_string())

    # Check date/time columns
    time_cols = [c for c in orders.columns if any(k in c.lower() for k in ["ts", "time", "date", "at"])]
    print(f"\nPotential time columns: {time_cols}")
    for c in time_cols:
        print(f"  Sample {c}: {orders[c].dropna().head(5).tolist()}")
        print(f"  Min/Max (str): {orders[c].dropna().min()}  -->  {orders[c].dropna().max()}")

    # Check source_system vs timestamp format/hour distribution
    if "source_system" in orders.columns:
        print("\nsource_system value counts:")
        print(orders["source_system"].value_counts(dropna=False).to_string())

    # Check test orders across columns
    print("\nChecking potential test order indicators:")
    for col in orders.columns:
        if orders[col].dtype == "object" or orders[col].dtype.name == "str" or "bool" in str(orders[col].dtype) or "test" in col.lower():
            sample = orders[col].astype(str)
            mask = sample.str.contains("test|qa|dummy|debug|internal|demo|fake", case=False, na=False)
            if mask.any():
                print(f"  Column '{col}' matches test pattern: {mask.sum()} rows | samples: {orders.loc[mask, col].value_counts().head(10).to_dict()}")

    # Also check customers.csv for test indicators
    print("\nChecking customers.csv for potential test indicators:")
    for col in customers.columns:
        sample = customers[col].astype(str)
        mask = sample.str.contains("test|qa|dummy|debug|internal|demo|fake", case=False, na=False)
        if mask.any():
            print(f"  customers.'{col}' matches test pattern: {mask.sum()} rows | samples: {customers.loc[mask, col].value_counts().head(10).to_dict()}")

    # Check experiment_assignment.csv
    print("\nExperiment assignment:")
    print(f"  Rows: {len(exp)}, unique customer_id: {exp['customer_id'].nunique()}")
    for c in exp.columns:
        if c != "customer_id":
            print(f"  {c} value counts:")
            print(exp[c].value_counts(dropna=False).to_string())

    # Check referential integrity
    print("\nReferential integrity:")
    if "customer_id" in orders.columns:
        missing_c = ~orders["customer_id"].isin(customers["customer_id"])
        print(f"  Orders with customer_id not in customers.csv: {missing_c.sum()} ({orders.loc[missing_c, 'customer_id'].nunique()} unique)")
        if missing_c.any():
            print("    Sample missing customer_ids:", orders.loc[missing_c, "customer_id"].value_counts().head(10).to_dict())
        missing_e = ~orders["customer_id"].isin(exp["customer_id"])
        print(f"  Orders with customer_id not in experiment_assignment.csv: {missing_e.sum()} ({orders.loc[missing_e, 'customer_id'].nunique()} unique)")
    if "store_id" in orders.columns:
        missing_s = ~orders["store_id"].isin(stores["store_id"])
        print(f"  Orders with store_id not in stores.csv: {missing_s.sum()}")
    if "rider_id" in orders.columns:
        missing_r = ~orders["rider_id"].isin(riders["rider_id"])
        print(f"  Orders with rider_id not in riders.csv: {missing_r.sum()}")

    # Check refunded orders detail
    if "status" in orders.columns:
        ref = orders[orders["status"].astype(str).str.upper().str.contains("REFUND", na=False)]
        print(f"\nRefunded rows: {len(ref)}")
        if len(ref) > 0:
            print(ref.head(5).to_string())
            # Check if refunded order_ids also have a DELIVERED row
            ref_oids = set(ref["order_id"])
            deliv = orders[orders["status"] == "DELIVERED"]
            print(f"  Refunded unique order_ids: {len(ref_oids)}")
            print(f"  Refunded order_ids also present as DELIVERED: {len(ref_oids & set(deliv['order_id']))}")
            print(f"  Refunded order_ids NOT in DELIVERED: {len(ref_oids - set(deliv['order_id']))}")

    print("\n" + "=" * 80)
    print("AUDIT COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()
