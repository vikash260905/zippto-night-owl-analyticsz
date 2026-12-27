"""
Zippto Night Owl Analytics — Data Cleaning & SQLite Pipeline
Extracts, audits, standardizes, deduplicates, converts UTC->IST, links refunds,
joins cost sheets & dimensions, and writes clean CSVs + SQLite DB.
"""

import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
PROCESSED.mkdir(parents=True, exist_ok=True)

LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00")
START_DATE = pd.Timestamp("2026-08-03 00:00:00")

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def main():
    print("=" * 80)
    print("RUNNING ZIPPTO NIGHT OWL CLEANING PIPELINE")
    print("=" * 80)

    # 1. Load raw data
    raw_orders = pd.read_csv(RAW / "orders.csv")
    customers = pd.read_csv(RAW / "customers.csv")
    stores = pd.read_csv(RAW / "stores.csv")
    riders = pd.read_csv(RAW / "riders.csv")
    experiment = pd.read_csv(RAW / "experiment_assignment.csv")
    rider_costs = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    with open(RAW / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    raw_row_count = len(raw_orders)
    print(f"Loaded raw orders: {raw_row_count:,} rows, {raw_orders.shape[1]} cols")

    # Inspect exact city strings before standardization
    print("\nRaw city spellings (repr -> count):")
    raw_city_counts = raw_orders["city"].value_counts(dropna=False).to_dict()
    for k, v in raw_city_counts.items():
        print(f"  {repr(k)}: {v:,}")

    # 2. Flag & audit UTC timestamps BEFORE deduplication (Q11!)
    is_utc_z = raw_orders["created_at"].astype(str).str.endswith("Z")
    is_legacy = raw_orders["source_system"] == "legacy_pos"
    assert (is_utc_z == is_legacy).all(), "Mismatch between Z suffix and legacy_pos!"
    raw_utc_rows = int(is_utc_z.sum())
    print(f"\n[Q11 Check] Raw rows with UTC timestamps (source_system='legacy_pos', ending in 'Z'): {raw_utc_rows:,}")

    # 3. Convert timestamps to IST (naive datetime)
    orders = raw_orders.copy()
    orders["is_utc_source"] = is_utc_z
    ist_ts = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
    ist_ts.loc[is_utc_z] = (
        pd.to_datetime(orders.loc[is_utc_z, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    ist_ts.loc[~is_utc_z] = pd.to_datetime(orders.loc[~is_utc_z, "created_at"])
    orders["created_at_ist"] = ist_ts
    assert orders["created_at_ist"].notna().all(), "Null timestamps after IST conversion!"

    # 4. Standardize city names
    orders["city_raw"] = orders["city"]
    orders["city"] = orders["city"].astype(str).str.strip().str.lower().map(CITY_MAP)
    unmapped = orders["city"].isna().sum()
    if unmapped > 0:
        print("UNMAPPED CITIES:", orders.loc[orders["city"].isna(), "city_raw"].unique().tolist())
        raise ValueError(f"Found {unmapped} unmapped city rows!")

    # Verify standardized city matches stores.csv (note: test orders check too)
    store_city_map = stores.set_index("store_id")["city"].to_dict()
    city_mismatch = (orders["city"] != orders["store_id"].map(store_city_map)).sum()
    print(f"City standardization complete: 13 variants -> 4 cities | Store mismatch count: {city_mismatch}")
    assert city_mismatch == 0, f"City mismatch vs stores.csv: {city_mismatch}"

    # Verify duplicate rows are truly identical after UTC->IST & city standardization
    dup_exact_raw = int(raw_orders.duplicated(keep="first").sum())
    dup_order_id_raw = int(orders.duplicated(subset=["order_id"], keep="first").sum())
    non_key_cols = [c for c in orders.columns if c not in ["order_id", "created_at", "source_system", "city_raw", "is_utc_source"]]
    dups_check = orders[orders.duplicated(subset=["order_id"], keep=False)]
    diff_after_norm = {
        c: int(dups_check.groupby("order_id")[c].nunique(dropna=False).gt(1).sum())
        for c in non_key_cols
    }
    diff_nonzero = {k: v for k, v in diff_after_norm.items() if v > 0}
    print(f"\n[Q10 Check] Raw exact full-row duplicates: {dup_exact_raw:,}")
    print(f"[Q10 Check] Raw duplicate order_id rows: {dup_order_id_raw:,}")
    print(f"Differences across duplicate pairs AFTER UTC->IST & city standardization: {diff_nonzero}")
    assert not diff_nonzero, f"Unexpected diffs inside duplicate pairs: {diff_nonzero}"

    # 5. Deduplicate (prefer 'app' row deterministically for clean provenance)
    orders_sorted = orders.sort_values(by=["order_id", "is_utc_source"], ascending=[True, True])
    dedup_mask = orders_sorted.duplicated(subset=["order_id"], keep="first")
    removed_dups_by_status = orders_sorted.loc[dedup_mask, "status"].value_counts().to_dict()
    removed_dups_by_test = orders_sorted.loc[dedup_mask, "is_test"].value_counts().to_dict()
    orders_dedup = orders_sorted.loc[~dedup_mask].copy()
    print(f"After deduplication: {len(orders_dedup):,} unique order_ids")
    print(f"  Removed dups by status: {removed_dups_by_status}")
    print(f"  Removed dups by is_test: {removed_dups_by_test}")

    # 6. Check raw non-test dedup count too (for full transparency in DQ report)
    raw_test_rows = int(raw_orders["is_test"].sum())
    dedup_test_rows = int(orders_dedup["is_test"].sum())
    orders_valid = orders_dedup.loc[~orders_dedup["is_test"]].copy()
    print(f"\nRemoved test orders: {raw_test_rows:,} raw rows ({dedup_test_rows:,} unique order_ids, all customer_id='C_TEST_QA')")

    # Also compute exact count if test orders removed FIRST then deduplicated
    raw_non_test = orders.loc[~orders["is_test"]]
    non_test_dup_order_ids = int(raw_non_test.duplicated(subset=["order_id"], keep="first").sum())
    print(f"  (Cross-check: duplicate order_ids among non-test rows only = {non_test_dup_order_ids:,})")

    # 7. Split DELIVERED, REFUNDED, CANCELLED
    delivered = orders_valid.loc[orders_valid["status"] == "DELIVERED"].copy()
    refunds = orders_valid.loc[orders_valid["status"] == "REFUNDED"].copy()
    cancelled = orders_valid.loc[orders_valid["status"] == "CANCELLED"].copy()
    print(f"\nClean unique orders by status:")
    print(f"  DELIVERED: {len(delivered):,}")
    print(f"  REFUNDED : {len(refunds):,} (separate negative GMV rows)")
    print(f"  CANCELLED: {len(cancelled):,}")
    assert len(delivered) + len(refunds) + len(cancelled) == len(orders_valid)

    # 8. Link refunds to original delivered orders via base_order_id
    refunds["base_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    assert refunds["base_order_id"].isin(delivered["order_id"]).all(), "Orphan refund rows found!"
    assert refunds["base_order_id"].nunique() == len(refunds), "Multiple refunds per order_id!"
    refunds["refund_amount"] = -refunds["gmv"]  # positive INR value
    refund_lookup = refunds.set_index("base_order_id")["refund_amount"].to_dict()

    delivered["refund_amount"] = delivered["order_id"].map(refund_lookup).fillna(0.0).round(2)
    delivered["is_refunded"] = delivered["refund_amount"] > 0
    delivered["net_gmv"] = (delivered["gmv"] - delivered["refund_amount"]).round(2)

    # 9. Add time features (IST)
    delivered["hour_ist"] = delivered["created_at_ist"].dt.hour
    delivered["order_date_ist"] = delivered["created_at_ist"].dt.strftime("%Y-%m-%d")
    delivered["day_of_week"] = delivered["created_at_ist"].dt.day_name()
    delivered["dow_num"] = delivered["created_at_ist"].dt.dayofweek  # 0=Mon..6=Sun
    delivered["is_weekend"] = delivered["dow_num"].isin([5, 6])
    delivered["week_num"] = ((delivered["created_at_ist"] - START_DATE).dt.days // 7) + 1
    delivered["is_night"] = delivered["hour_ist"].isin([0, 1, 2, 3])
    delivered["day_night"] = np.where(delivered["is_night"], "Night (00-04 IST)", "Day (04-24 IST)")
    delivered["since_launch"] = delivered["created_at_ist"] >= LAUNCH_TS
    delivered["period"] = np.where(delivered["since_launch"], "Post-Launch (W9-W16)", "Pre-Launch (W1-W8)")
    delivered["is_on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]
    delivered["delay_minutes"] = delivered["delivered_minutes"] - delivered["promised_minutes"]
    delivered["promo_code_clean"] = delivered["promo_code"].fillna("NONE")

    # Sanity check dates & weeks
    assert delivered["week_num"].min() == 1 and delivered["week_num"].max() == 16, "Weeks should be 1..16!"
    assert (delivered.loc[~delivered["since_launch"], "is_night"] == False).all(), "Unexpected pre-launch night orders!"

    # 10. Join dimensions & cost sheets
    delivered = delivered.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    delivered = delivered.merge(experiment[["customer_id", "experiment_group"]], on="customer_id", how="left")
    delivered = delivered.merge(rider_costs.rename(columns={"hour": "hour_ist", "rider_cost_per_order": "rider_cost"}), on="hour_ist", how="left")
    assert delivered["night_enabled"].notna().all()
    assert delivered["experiment_group"].notna().all()
    assert delivered["rider_cost"].notna().all()

    # Verify night orders only come from night_enabled stores
    assert (delivered.loc[delivered["is_night"], "night_enabled"] == True).all(), "Night order from non-night store!"

    # 11. Build complete store_nights table (ALL 16 night-enabled stores x ALL 56 nights since launch)
    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()
    launch_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D").strftime("%Y-%m-%d")
    store_nights = (
        night_stores.assign(_key=1)
        .merge(pd.DataFrame({"order_date_ist": launch_dates, "_key": 1}), on="_key")
        .drop(columns=["_key"])
    )
    night_counts = (
        delivered.loc[delivered["since_launch"] & delivered["is_night"]]
        .groupby(["store_id", "order_date_ist"])
        .size()
        .reset_index(name="night_orders")
    )
    store_nights = store_nights.merge(night_counts, on=["store_id", "order_date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["night_store_cost"] = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    store_nights["cost_per_order"] = np.where(
        store_nights["night_orders"] > 0,
        store_nights["night_store_cost"] / store_nights["night_orders"],
        np.nan,
    )
    zero_order_sn = int((store_nights["night_orders"] == 0).sum())
    print(f"\nOperating store-nights since launch: {len(store_nights)} (16 stores x 56 nights)")
    print(f"  Zero-order store-nights: {zero_order_sn}")
    print(f"  Orders per store-night: min={store_nights['night_orders'].min()}, max={store_nights['night_orders'].max()}, mean={store_nights['night_orders'].mean():.2f}")
    print(f"  Total night store cost: INR {store_nights['night_store_cost'].sum():,.2f}")

    # Merge allocated store cost onto night orders
    delivered = delivered.merge(
        store_nights[["store_id", "order_date_ist", "cost_per_order"]].rename(columns={"cost_per_order": "sn_cost_per_order"}),
        on=["store_id", "order_date_ist"],
        how="left",
    )
    delivered["allocated_night_store_cost"] = np.where(
        delivered["since_launch"] & delivered["is_night"],
        delivered["sn_cost_per_order"],
        0.0,
    )
    delivered.drop(columns=["sn_cost_per_order"], inplace=True)

    # 12. Calculate unit economics (EXACT cost_sheet.json formula + refund sensitivity)
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    delivered["packaging_cost"] = pkg_cost
    delivered["goods_after_discount"] = (delivered["gmv"] - delivered["discount"]).round(4)
    delivered["net_revenue_goods"] = (gm_rate * (delivered["gmv"] - delivered["discount"])).round(4)
    delivered["net_revenue"] = (delivered["net_revenue_goods"] + delivered["delivery_fee"]).round(4)
    delivered["total_variable_cost"] = (delivered["rider_cost"] + delivered["packaging_cost"]).round(4)
    delivered["total_cost"] = (delivered["rider_cost"] + delivered["packaging_cost"] + delivered["allocated_night_store_cost"]).round(4)
    delivered["contribution_margin"] = (delivered["net_revenue"] - delivered["total_cost"]).round(4)
    # Alternative sensitivity: deducting gross margin lost on refunded GMV
    delivered["net_revenue_ex_refund"] = (gm_rate * (delivered["gmv"] - delivered["discount"] - delivered["refund_amount"]) + delivered["delivery_fee"]).round(4)
    delivered["contribution_margin_ex_refund"] = (delivered["net_revenue_ex_refund"] - delivered["total_cost"]).round(4)

    # Check discount / promo stats
    for pc in ["SAVE15", "NIGHT15", "NONE"]:
        sub = delivered[delivered["promo_code_clean"] == pc]
        print(f"  Promo {pc}: n={len(sub):,}, mean_disc={sub['discount'].mean():.2f}, max_disc={sub['discount'].max():.2f}")

    # Check experiment vs delivery_fee
    night_sl = delivered[delivered["since_launch"] & delivered["is_night"]]
    print("\nExperiment group vs delivery_fee (Night, Since Launch):")
    print(pd.crosstab(night_sl["experiment_group"], night_sl["delivery_fee"], margins=True).to_string())

    # 13. Save clean CSVs
    delivered.sort_values("created_at_ist", inplace=True)
    refunds.sort_values("created_at_ist", inplace=True)
    cancelled.sort_values("created_at_ist", inplace=True)

    # Stringify timestamps cleanly for SQLite & CSV portability
    deliv_out = delivered.copy()
    deliv_out["created_at_ist"] = deliv_out["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
    ref_out = refunds.copy()
    ref_out["created_at_ist"] = ref_out["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
    canc_out = cancelled.copy()
    canc_out["created_at_ist"] = canc_out["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")

    deliv_out.to_csv(PROCESSED / "orders_delivered_clean.csv", index=False)
    ref_out.to_csv(PROCESSED / "orders_refunds_clean.csv", index=False)
    canc_out.to_csv(PROCESSED / "orders_cancelled_clean.csv", index=False)
    store_nights.to_csv(PROCESSED / "store_nights.csv", index=False)

    # 14. Build SQLite database (zippto.db)
    db_path = PROCESSED / "zippto.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)

    # Write raw_orders for reproducible SQL audit of Q10 & Q11
    raw_orders.to_sql("raw_orders", conn, index=False, if_exists="replace")
    deliv_out.to_sql("orders_delivered", conn, index=False, if_exists="replace")
    ref_out.to_sql("orders_refunds", conn, index=False, if_exists="replace")
    canc_out.to_sql("orders_cancelled", conn, index=False, if_exists="replace")
    customers.to_sql("customers", conn, index=False, if_exists="replace")
    stores.to_sql("stores", conn, index=False, if_exists="replace")
    riders.to_sql("riders", conn, index=False, if_exists="replace")
    experiment.to_sql("experiment_assignment", conn, index=False, if_exists="replace")
    rider_costs.to_sql("cost_rider_by_hour", conn, index=False, if_exists="replace")
    store_nights.to_sql("store_nights", conn, index=False, if_exists="replace")

    # Helpful indexes for fast SQLite queries in dashboard & chatbot
    cur = conn.cursor()
    indexes = [
        "CREATE INDEX idx_deliv_date ON orders_delivered(order_date_ist)",
        "CREATE INDEX idx_deliv_city ON orders_delivered(city)",
        "CREATE INDEX idx_deliv_cust ON orders_delivered(customer_id)",
        "CREATE INDEX idx_deliv_store ON orders_delivered(store_id)",
        "CREATE INDEX idx_deliv_launch_night ON orders_delivered(since_launch, is_night)",
        "CREATE INDEX idx_exp_cust ON experiment_assignment(customer_id)",
        "CREATE INDEX idx_ref_base ON orders_refunds(base_order_id)",
    ]
    for idx_sql in indexes:
        cur.execute(idx_sql)
    conn.commit()
    conn.close()

    # 15. Save DQ summary JSON
    dq_summary = {
        "raw_rows": raw_row_count,
        "raw_utc_rows_q11": raw_utc_rows,
        "raw_app_ist_rows": raw_row_count - raw_utc_rows,
        "raw_exact_full_row_duplicates": dup_exact_raw,
        "raw_duplicate_order_id_rows_q10": dup_order_id_raw,
        "non_test_duplicate_order_id_rows": non_test_dup_order_ids,
        "removed_dups_by_status": {str(k): int(v) for k, v in removed_dups_by_status.items()},
        "removed_dups_by_is_test": {str(k): int(v) for k, v in removed_dups_by_test.items()},
        "raw_test_rows": raw_test_rows,
        "dedup_test_rows": dedup_test_rows,
        "raw_city_variants": len(raw_city_counts),
        "raw_city_counts": {str(k): int(v) for k, v in raw_city_counts.items()},
        "canonical_cities": sorted(delivered["city"].unique().tolist()),
        "clean_unique_orders_total": int(len(orders_valid)),
        "clean_delivered_orders_q1": int(len(delivered)),
        "clean_refund_rows": int(len(refunds)),
        "clean_cancelled_rows": int(len(cancelled)),
        "delivered_pre_launch": int((~delivered["since_launch"]).sum()),
        "delivered_post_launch": int(delivered["since_launch"].sum()),
        "delivered_post_launch_day": int((delivered["since_launch"] & ~delivered["is_night"]).sum()),
        "delivered_post_launch_night": int((delivered["since_launch"] & delivered["is_night"]).sum()),
        "date_min_ist": deliv_out["created_at_ist"].min(),
        "date_max_ist": deliv_out["created_at_ist"].max(),
        "operating_store_nights": int(len(store_nights)),
        "zero_order_store_nights": zero_order_sn,
        "total_night_store_cost_inr": float(store_nights["night_store_cost"].sum()),
        "cost_sheet": cost_sheet,
        "refund_timestamp_offset_hours": 6.0,
    }
    with open(PROCESSED / "dq_summary.json", "w", encoding="utf-8") as f:
        json.dump(dq_summary, f, indent=2)

    print(f"\nSaved cleaned CSVs and SQLite DB to {PROCESSED}")
    print(f"DB size: {db_path.stat().st_size / (1024*1024):.1f} MB")
    print("=" * 80)
    print("CLEANING PIPELINE COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
