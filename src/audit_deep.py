from pathlib import Path
import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
orders = pd.read_csv(RAW / "orders.csv")
stores = pd.read_csv(RAW / "stores.csv")
customers = pd.read_csv(RAW / "customers.csv")

print("=== 1. DUPLICATE ORDER_ID DEEP DIVE ===")
dups = orders[orders.duplicated(subset=["order_id"], keep=False)].sort_values("order_id")
print(f"Total rows sharing an order_id: {len(dups)}, unique order_ids duplicated: {dups['order_id'].nunique()}")
print(f"Count of order_ids appearing >2 times: {(dups.groupby('order_id').size() > 2).sum()}")
print("\nWhich columns differ across duplicate pairs?")
for col in orders.columns:
    if col == "order_id":
        continue
    n_diff = dups.groupby("order_id")[col].nunique(dropna=False).gt(1).sum()
    if n_diff > 0:
        print(f"  {col}: differs in {n_diff} duplicate order_ids")

print("\nSample non-exact duplicate pairs:")
non_exact_oids = dups.groupby("order_id")["city"].nunique().pipe(lambda s: s[s > 1]).index[:5]
if len(non_exact_oids) > 0:
    print(dups[dups["order_id"].isin(non_exact_oids)].to_string())

# Check if any duplicate differs in anything other than city
diff_other = {}
for col in orders.columns:
    if col in ["order_id", "city"]:
        continue
    cnt = dups.groupby("order_id")[col].nunique(dropna=False).gt(1).sum()
    if cnt > 0:
        diff_other[col] = cnt
print("Diffs excluding city:", diff_other)

# If created_at differs, inspect sample
if "created_at" in diff_other:
    oids = dups.groupby("order_id")["created_at"].nunique().pipe(lambda s: s[s > 1]).index[:5]
    print("\nSample duplicate pairs where created_at differs:")
    print(dups[dups["order_id"].isin(oids)].to_string())

# If gmv differs, inspect sample
if "gmv" in diff_other:
    oids = dups.groupby("order_id")["gmv"].nunique().pipe(lambda s: s[s > 1]).index[:5]
    print("\nSample duplicate pairs where gmv differs:")
    print(dups[dups["order_id"].isin(oids)].to_string())

print("\n=== 2. UTC / SOURCE_SYSTEM TIMESTAMP DEEP DIVE ===")
ends_z = orders["created_at"].str.endswith("Z")
has_t = orders["created_at"].str.contains("T")
print(pd.crosstab(orders["source_system"], [ends_z.rename("ends_with_Z"), has_t.rename("has_T")], margins=True))

print("\nCheck hour distribution BEFORE converting UTC:")
# Naive parse
naive_dt = pd.to_datetime(orders["created_at"].str.replace("T", " ").str.replace("Z", ""), format="mixed")
print(pd.crosstab(naive_dt.dt.hour.rename("raw_hour"), orders["source_system"]))

# Convert legacy_pos / ends_with_Z from UTC to IST
ist_dt = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
utc_mask = ends_z
ist_dt.loc[utc_mask] = pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
ist_dt.loc[~utc_mask] = pd.to_datetime(orders.loc[~utc_mask, "created_at"])

print("\nCheck hour distribution AFTER converting UTC -> IST:")
print(pd.crosstab(ist_dt.dt.hour.rename("ist_hour"), orders["source_system"]))

print("\nIST timestamp min/max:")
print("  min:", ist_dt.min())
print("  max:", ist_dt.max())
print("  date range (IST):", ist_dt.dt.date.min(), "to", ist_dt.dt.date.max(), f"({ist_dt.dt.date.nunique()} unique dates)")

print("\n=== 3. REFUND LINKAGE DEEP DIVE ===")
ref = orders[orders["status"] == "REFUNDED"].copy()
ref["base_order_id"] = ref["order_id"].str.replace(r"-R$", "", regex=True)
deliv = orders[orders["status"] == "DELIVERED"]
canc = orders[orders["status"] == "CANCELLED"]
print(f"All REFUNDED order_ids end with '-R': {ref['order_id'].str.endswith('-R').all()}")
print(f"Unique base_order_ids in REFUNDED: {ref['base_order_id'].nunique()}")
print(f"Base order_ids found in DELIVERED: {ref['base_order_id'].isin(deliv['order_id']).sum()} / {len(ref)}")
print(f"Base order_ids found in CANCELLED: {ref['base_order_id'].isin(canc['order_id']).sum()} / {len(ref)}")

# Compare refund GMV vs original delivered GMV
deliv_dedup = deliv.drop_duplicates(subset=["order_id"]).copy()
deliv_dedup["orig_created_at_ist"] = ist_dt.loc[deliv_dedup.index]
deliv_dedup = deliv_dedup.set_index("order_id")
ref_dedup = ref.drop_duplicates(subset=["order_id"]).copy()
ref_dedup["orig_gmv"] = ref_dedup["base_order_id"].map(deliv_dedup["gmv"])
ref_dedup["orig_created_at_ist"] = ref_dedup["base_order_id"].map(deliv_dedup["orig_created_at_ist"])
ref_dedup["ref_created_at_ist"] = ist_dt.loc[ref_dedup.index]
ref_dedup["gmv_diff"] = (ref_dedup["orig_gmv"] + ref_dedup["gmv"]).round(2)
print("Refund GMV vs Original GMV (orig + refund):")
print("  Exact full refunds (diff == 0):", (ref_dedup["gmv_diff"] == 0).sum())
print("  Partial refunds (diff > 0):", (ref_dedup["gmv_diff"] > 0).sum())
print("  Over refunds (diff < 0):", (ref_dedup["gmv_diff"] < 0).sum())
print("  Missing orig_gmv:", ref_dedup["orig_gmv"].isna().sum())
if (ref_dedup["gmv_diff"] != 0).any():
    print("Sample partial/diff refunds:")
    print(ref_dedup[ref_dedup["gmv_diff"] != 0][["order_id", "base_order_id", "orig_gmv", "gmv", "gmv_diff"]].head(5).to_string())

# Check whether refund timestamp differs from original order timestamp (e.g. night vs day!)
ref_dedup["orig_is_night"] = ref_dedup["orig_created_at_ist"].dt.hour.between(0, 3)
ref_dedup["ref_is_night"] = ref_dedup["ref_created_at_ist"].dt.hour.between(0, 3)
print("\nRefund night/day vs Original order night/day (deduplicated):")
print(pd.crosstab(ref_dedup["orig_is_night"], ref_dedup["ref_is_night"], margins=True))
print("Timestamp diff (ref - orig) summary:")
print((ref_dedup["ref_created_at_ist"] - ref_dedup["orig_created_at_ist"]).describe())

print("\n=== 4. TEST ORDERS OVERLAP ===")
test = orders[orders["is_test"]]
print(f"is_test rows: {len(test)}")
print(test["status"].value_counts().to_string())
print(f"is_test unique order_ids: {test['order_id'].nunique()} (dups within test: {test.duplicated(subset=['order_id']).sum()})")
print(f"is_test order_ids overlapping non-test: {test['order_id'].isin(orders[~orders['is_test']]['order_id']).sum()}")
print(f"is_test ending with Z (UTC): {test['created_at'].str.endswith('Z').sum()}")
print(f"is_test customer_id unique: {test['customer_id'].unique().tolist()}")

print("\n=== 5. DELIVERED ORDERS & NIGHT_ENABLED STORES ===")
ord_clean = orders.drop_duplicates(subset=["order_id"]).copy()
ord_clean["ist_dt"] = ist_dt.loc[ord_clean.index]
ord_clean["hour_ist"] = ord_clean["ist_dt"].dt.hour
ord_clean["is_night"] = ord_clean["hour_ist"].between(0, 3)
ord_clean["since_launch"] = ord_clean["ist_dt"] >= pd.Timestamp("2026-09-28 00:00:00")
ord_clean = ord_clean.merge(stores, on="store_id", suffixes=("", "_store"))

d_clean = ord_clean[(~ord_clean["is_test"]) & (ord_clean["status"] == "DELIVERED")]
print("Delivered orders by since_launch & is_night:")
print(pd.crosstab(d_clean["since_launch"], d_clean["is_night"], margins=True))
print("\nDelivered orders by night_enabled & is_night (since launch):")
print(pd.crosstab(d_clean[d_clean["since_launch"]]["night_enabled"], d_clean[d_clean["since_launch"]]["is_night"], margins=True))
print("\nDelivered orders by night_enabled & is_night (PRE launch):")
print(pd.crosstab(d_clean[~d_clean["since_launch"]]["night_enabled"], d_clean[~d_clean["since_launch"]]["is_night"], margins=True))

# Check city mismatch between orders (canonicalized) and stores
city_map = {
    "Bengaluru": "Bengaluru", "bengaluru": "Bengaluru", "Bangalore": "Bengaluru", "BLR": "Bengaluru",
    "Mumbai": "Mumbai", "mumbai": "Mumbai", "Bombay": "Mumbai",
    "Gurugram": "Gurugram", "Gurgaon": "Gurugram", "gurugram": "Gurugram",
    "Hyderabad": "Hyderabad", "hyderabad": "Hyderabad", "Hyd": "Hyderabad",
}
ord_clean["city_std"] = ord_clean["city"].map(city_map)
print("\nUnmapped cities:", ord_clean["city_std"].isna().sum())
print("City mismatch between order city_std and store city:", (ord_clean["city_std"] != ord_clean["city_store"]).sum())

# Check duplicate order counts by status AFTER removing test orders!
print("\n=== 6. DUPLICATE COUNTS BREAKDOWN (RAW vs NON-TEST vs DELIVERED) ===")
print("Raw duplicate order_ids:", orders.duplicated(subset=["order_id"], keep="first").sum())
print("Raw duplicate order_ids by status:")
print(orders[orders.duplicated(subset=["order_id"], keep="first")]["status"].value_counts().to_string())
print("Raw duplicate order_ids by is_test:")
print(orders[orders.duplicated(subset=["order_id"], keep="first")]["is_test"].value_counts().to_string())

# Check number of nights since launch
sl_nights = d_clean[(d_clean["since_launch"]) & (d_clean["is_night"])]
all_dates_sl = pd.date_range("2026-09-28", "2026-11-22", freq="D")
print(f"\nMax IST date in delivered orders: {d_clean['ist_dt'].max()}")
print(f"Unique night dates since launch in delivered orders: {sl_nights['ist_dt'].dt.date.nunique()}")
print(f"  min night date: {sl_nights['ist_dt'].dt.date.min()} | max night date: {sl_nights['ist_dt'].dt.date.max()}")
print(f"Store-nights observed (night_enabled=True, with >=1 delivered order): {sl_nights.groupby(['store_id', sl_nights['ist_dt'].dt.date]).ngroups}")
print(f"Total possible store-nights (16 stores * 56 days): {16 * 56}")
print(f"Unique dates since launch (all hours): {d_clean[d_clean['since_launch']]['ist_dt'].dt.date.nunique()}")

# Check experiment & promo_code & delivery_fee
print("\n=== 7. PROMO CODE, DISCOUNT & DELIVERY FEE ===")
print(pd.crosstab([d_clean["since_launch"], d_clean["is_night"]], d_clean["delivery_fee"], margins=True))
print(pd.crosstab([d_clean["since_launch"], d_clean["is_night"]], d_clean["promo_code"].fillna("NONE"), margins=True))
