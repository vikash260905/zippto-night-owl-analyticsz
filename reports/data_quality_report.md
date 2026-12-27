# Zippto Night Owl — Data Quality Audit & Cleaning Report

| Stage | Row Count | Change | Notes |
|---|---|---|---|
| Raw `orders.csv` | 340,249 | — | 16 weeks (3 Aug – 22 Nov 2026 IST; refund tail to 23 Nov 05:03 IST) |
| UTC Timestamp Conversion | 340,249 | **0 dropped** | **102,224** `legacy_pos` rows (trailing `Z`) converted UTC → IST (+05:30) |
| City Standardization | 340,249 | **0 dropped** | **13 raw variants** (incl. trailing spaces!) mapped to 4 canonical cities |
| Duplicate Removal (`order_id`) | 336,547 | **−3,702** | 1,133 exact full-row dups + 2,569 hidden cross-system/city-variant dups |
| Test Orders (`is_test = True`) | 335,647 | **−900** | 917 raw rows (900 unique `order_id`s), all `customer_id = 'C_TEST_QA'` |
| Exclude `REFUNDED` negative rows | 325,642 | **−10,005** | Joined via `base_order_id` (strip `-R`) onto parent delivered order |
| Exclude `CANCELLED` orders | **316,981** | **−8,661** | Final cleaned delivered order table used for business questions |

## 6 Planted Data Quality Traps Found & Resolved

1. **Hidden Cross-System & City-Variant Duplicates (Q10):** Naive `DROP_DUPLICATES()` / `SELECT DISTINCT *` removes only **1,133** rows, missing **2,569** duplicate pairs where one copy came from `legacy_pos` (UTC) and the other from `app` (IST), or differed in city spelling. Deduplicating on `order_id` (verified **0** column diffs after normalization!) removes all **3,702** duplicate rows.
2. **Mixed UTC & IST Timestamps (Q11):** Exactly **102,224** rows (30.0%) come from `legacy_pos` stamped in ISO UTC (`...T...Z`), distorting hourly demand before conversion. After converting to `Asia/Kolkata` (+05:30), the `app` : `legacy_pos` ratio stabilizes cleanly at ~70:30 across all 24 hours.
3. **13 City Spelling Variants (incl. Trailing Whitespace):** `'bengaluru '` and `'hyderabad '` carry invisible trailing spaces, alongside `'Bangalore'`, `'BLR'`, `'Bombay'`, `'Gurgaon'`, and `'Hyd'`. Standardizing with `.strip().lower()` yields **0 mismatches** against `stores.csv`.
4. **QA / Test Order Contamination:** **917** raw rows (`is_test = True`, all `customer_id = 'C_TEST_QA'`) do not exist in `customers.csv` or `experiment_assignment.csv` and are cleanly removed.
5. **Refund Timestamp Offset Trap (+6 Hours!):** Every `REFUNDED` row (`order_id` suffixed `-R`) is stamped **exactly +6.00 hours** after its parent delivered order. Grouping refunds by their own timestamp wrongly shifts **1,357** night refunds into day hours and **2,946** day refunds into night hours! Joining by `base_order_id` restores exact segment & city refund attribution (100% match, 0 orphans).
6. **Fixed Night Store Cost Allocation:** `cost_sheet.json` requires spreading **₹2,300/store-night** across all night-enabled stores (`16 × 56 = 896` store-nights = **₹20,60,800**) since launch, explicitly preserving zero-order store-nights in the `store_nights` table (**0** zero-order store-nights observed in this dataset; min 10, max 66, mean 32.75 orders/store-night).

## Raw City Variants Mapped

| Raw Value (`repr`) | Raw Rows | Status |
|---|---|---|
| `'Bengaluru'` | 80,300 | Standardized |
| `'Mumbai'` | 72,839 | Standardized |
| `'Gurugram'` | 42,640 | Standardized |
| `'Hyderabad'` | 42,111 | Standardized |
| `'Bombay'` | 15,687 | Standardized |
| `'mumbai'` | 15,577 | Standardized |
| `'bengaluru '` | 11,624 | Standardized |
| `'Bangalore'` | 11,578 | Standardized |
| `'BLR'` | 11,501 | Standardized |
| `'Gurgaon'` | 9,228 | Standardized |
| `'gurugram'` | 9,088 | Standardized |
| `'hyderabad '` | 9,041 | Standardized |
| `'Hyd'` | 9,035 | Standardized |
