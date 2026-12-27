-- ============================================================================
-- Zippto Night Owl Analytics — All 12 Official Business Questions (SQLite)
-- Definitions:
--   Night        = orders placed 00:00-03:59:59 IST (is_night = 1)
--   Since launch = orders placed >= '2026-09-28 00:00:00' IST (since_launch = 1)
--   Cleaned data = orders_delivered (DELIVERED only, non-test, deduplicated, IST,
--                  canonical city, refunds joined via base_order_id without '-R')
-- ============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS cleaned_delivered_orders
FROM orders_delivered;

-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr
FROM orders_delivered
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: What share of orders since launch are night orders (%)?
SELECT
    COUNT(*) AS total_orders_since_launch,
    SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = 1;

-- Q4: What is the average order value (GMV) of night and day orders since launch?
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv_inr,
    ROUND(AVG(gmv - discount), 2) AS avg_gmv_after_discount_inr
FROM orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5: What is the on-time % (delivered <= promised minutes) for night and day orders since launch?
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min
FROM orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q6: Contribution margin per order for night and day orders since launch
-- (Net revenue = 22% * (GMV - discount) + delivery_fee; costs = rider + packaging + night store incl. 0-order store-nights)
WITH store_night_totals AS (
    SELECT
        SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
),
segment_econ AS (
    SELECT
        is_night,
        COUNT(*) AS orders,
        SUM(0.22 * (gmv - discount) + delivery_fee) AS net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM orders_delivered
    WHERE since_launch = 1
    GROUP BY is_night
)
SELECT
    CASE WHEN e.is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    e.orders,
    ROUND(e.net_revenue / e.orders, 2) AS net_rev_per_order,
    ROUND(e.total_rider_cost / e.orders, 2) AS rider_cost_per_order,
    ROUND(e.total_packaging_cost / e.orders, 2) AS packaging_cost_per_order,
    ROUND((CASE WHEN e.is_night = 1 THEN s.total_night_store_cost ELSE 0 END) / e.orders, 2) AS store_cost_per_order,
    ROUND((e.net_revenue - e.total_rider_cost - e.total_packaging_cost
           - (CASE WHEN e.is_night = 1 THEN s.total_night_store_cost ELSE 0 END)) / e.orders, 2) AS cm_per_order_inr,
    ROUND(e.net_revenue - e.total_rider_cost - e.total_packaging_cost
          - (CASE WHEN e.is_night = 1 THEN s.total_night_store_cost ELSE 0 END), 2) AS total_cm_inr
FROM segment_econ e
CROSS JOIN store_night_totals s
ORDER BY e.is_night DESC;

-- Q7: Which city has the most negative contribution margin per night order?
WITH city_store_cost AS (
    SELECT city, SUM(night_store_cost) AS total_store_cost
    FROM store_nights
    GROUP BY city
),
city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(0.22 * (gmv - discount) + delivery_fee) AS net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY city
)
SELECT
    c.city,
    c.night_orders,
    ROUND(c.net_revenue / c.night_orders, 2) AS net_rev_per_order,
    ROUND(c.total_rider_cost / c.night_orders, 2) AS rider_cost_per_order,
    ROUND(c.total_packaging_cost / c.night_orders, 2) AS packaging_per_order,
    ROUND(s.total_store_cost / c.night_orders, 2) AS store_cost_per_order,
    ROUND((c.net_revenue - c.total_rider_cost - c.total_packaging_cost - s.total_store_cost) / c.night_orders, 2) AS cm_per_night_order_inr,
    ROUND(c.net_revenue - c.total_rider_cost - c.total_packaging_cost - s.total_store_cost, 2) AS total_night_cm_inr
FROM city_night_orders c
JOIN city_store_cost s ON c.city = s.city
ORDER BY cm_per_night_order_inr ASC;

-- Q8: Night repeat rate (% of customers with >=1 night order since launch who placed 2+)
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_1plus_night_orders,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS customers_with_2plus_night_orders,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch
-- (Refunds matched to original order via base_order_id -> accurate hour & period!)
SELECT
    CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_gmv_pct,
    ROUND(100.0 * SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS refund_rate_orders_pct
FROM orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10: How many duplicate order rows did you remove?
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT
    COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE source_system = 'legacy_pos'
  AND created_at LIKE '%Z';

-- Q12: Experiment — night orders per assigned user (free_delivery vs control) & % lift
WITH night_per_cust AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(contribution_margin) AS night_cm
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
),
user_night AS (
    SELECT
        e.experiment_group,
        e.customer_id,
        COALESCE(d.night_orders, 0) AS night_orders,
        COALESCE(d.night_gmv, 0) AS night_gmv,
        COALESCE(d.night_cm, 0) AS night_cm
    FROM experiment_assignment e
    LEFT JOIN night_per_cust d ON e.customer_id = d.customer_id
),
group_stats AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) AS converting_users,
        ROUND(100.0 * SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS conversion_rate_pct,
        1.0 * SUM(night_orders) / COUNT(*) AS orders_per_user,
        ROUND(SUM(night_gmv) / NULLIF(SUM(night_orders), 0), 2) AS night_aov_inr,
        ROUND(SUM(night_cm) / NULLIF(SUM(night_orders), 0), 2) AS night_cm_per_order_inr,
        ROUND(SUM(night_cm) / COUNT(*), 2) AS night_cm_per_user_inr
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    g.*,
    ROUND(100.0 * (g.orders_per_user - c.orders_per_user) / c.orders_per_user, 2) AS lift_vs_control_pct
FROM group_stats g
CROSS JOIN (SELECT orders_per_user FROM group_stats WHERE experiment_group = 'control') c
ORDER BY g.experiment_group DESC;
