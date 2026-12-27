-- ============================================================================
-- Zippto Night Owl Analytics — Data Quality Audit Queries (SQLite)
-- Targets: raw_orders (340,249 rows) & cleaned tables in data/processed/zippto.db
-- ============================================================================

-- DQ1: Raw row counts by status and test flag
SELECT
    status,
    is_test,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids
FROM raw_orders
GROUP BY status, is_test
ORDER BY status, is_test;

-- DQ2 (Q11): Raw rows with timestamps stamped in UTC (legacy_pos / trailing 'Z')
SELECT
    COUNT(*) AS utc_raw_rows
FROM raw_orders
WHERE created_at LIKE '%Z';

-- DQ3: Cross-check UTC suffix vs source_system
SELECT
    source_system,
    CASE WHEN created_at LIKE '%Z' THEN 'UTC (Z)' ELSE 'IST (naive)' END AS ts_format,
    COUNT(*) AS row_count
FROM raw_orders
GROUP BY source_system, ts_format
ORDER BY source_system;

-- DQ4 (Q10): Duplicate order_id rows removed (raw - distinct)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- DQ5: Duplicate order_id rows breakdown by status
SELECT
    status,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows
FROM raw_orders
GROUP BY status
ORDER BY duplicate_rows DESC;

-- DQ6: Exact full-row duplicates vs cross-system / city-variant duplicates
-- (Demonstrates why naive SELECT DISTINCT misses 2,569 duplicate order_ids!)
WITH exact_distinct AS (
    SELECT DISTINCT * FROM raw_orders
)
SELECT
    (SELECT COUNT(*) FROM raw_orders) AS total_raw_rows,
    (SELECT COUNT(*) FROM exact_distinct) AS exact_distinct_rows,
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM exact_distinct) AS exact_full_row_dups,
    (SELECT COUNT(DISTINCT order_id) FROM raw_orders) AS unique_order_ids,
    (SELECT COUNT(*) FROM exact_distinct) - (SELECT COUNT(DISTINCT order_id) FROM raw_orders) AS hidden_cross_format_dups;

-- DQ7: All 13 raw city spelling variants (including trailing spaces!)
SELECT
    '[' || city || ']' AS city_bracketed,
    LENGTH(city) AS char_len,
    COUNT(*) AS raw_rows
FROM raw_orders
GROUP BY city
ORDER BY raw_rows DESC;

-- DQ8: Test orders check (all flagged is_test = 1)
SELECT
    customer_id,
    status,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids
FROM raw_orders
WHERE is_test = 1
GROUP BY customer_id, status;

-- DQ9: Orphan refund linkage verification (should return 0 unmatched)
SELECT
    COUNT(*) AS total_clean_refunds,
    SUM(CASE WHEN d.order_id IS NOT NULL THEN 1 ELSE 0 END) AS matched_delivered_orders,
    SUM(CASE WHEN d.order_id IS NULL THEN 1 ELSE 0 END) AS orphan_refunds
FROM orders_refunds r
LEFT JOIN orders_delivered d ON r.base_order_id = d.order_id;

-- DQ10: Verify refund timestamp offset (+6 hours after original order)
SELECT
    COUNT(*) AS refund_count,
    ROUND(MIN((julianday(r.created_at_ist) - julianday(d.created_at_ist)) * 24), 2) AS min_hours_after_order,
    ROUND(AVG((julianday(r.created_at_ist) - julianday(d.created_at_ist)) * 24), 2) AS avg_hours_after_order,
    ROUND(MAX((julianday(r.created_at_ist) - julianday(d.created_at_ist)) * 24), 2) AS max_hours_after_order
FROM orders_refunds r
JOIN orders_delivered d ON r.base_order_id = d.order_id;

-- DQ11: Verify zero-order store-nights count since launch (2026-09-28 to 2026-11-22)
SELECT
    COUNT(*) AS total_operating_store_nights,
    SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
    MIN(night_orders) AS min_orders_per_store_night,
    MAX(night_orders) AS max_orders_per_store_night,
    ROUND(AVG(night_orders), 2) AS avg_orders_per_store_night
FROM store_nights;
