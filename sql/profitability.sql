-- ============================================================================
-- Zippto Night Owl Analytics — Deep Profitability & Operational Queries (SQLite)
-- ============================================================================

-- P1: Contribution margin by hour (since launch)
-- Note: Night store fixed cost (INR 2,300/store-night) allocated across store-night orders
SELECT
    hour_ist,
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS segment,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(packaging_cost), 2) AS avg_packaging,
    ROUND(AVG(allocated_night_store_cost), 2) AS avg_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr,
    ROUND(AVG(contribution_margin_ex_refund), 2) AS cm_per_order_ex_refund
FROM orders_delivered
WHERE since_launch = 1
GROUP BY hour_ist, is_night
ORDER BY hour_ist;

-- P2: Store-level night profitability (all 16 night-enabled stores)
WITH sn_cost AS (
    SELECT store_id, city, COUNT(*) AS operating_nights, SUM(night_store_cost) AS fixed_store_cost
    FROM store_nights
    GROUP BY store_id, city
),
sn_orders AS (
    SELECT
        store_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS gross_gmv,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        AVG(gmv) AS aov,
        100.0 * AVG(CASE WHEN is_on_time = 1 THEN 1.0 ELSE 0.0 END) AS on_time_pct
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY store_id
)
SELECT
    c.store_id,
    c.city,
    c.operating_nights,
    o.night_orders,
    ROUND(1.0 * o.night_orders / c.operating_nights, 2) AS orders_per_night,
    ROUND(o.aov, 2) AS aov_inr,
    ROUND(o.on_time_pct, 2) AS on_time_pct,
    ROUND(c.fixed_store_cost / o.night_orders, 2) AS store_cost_per_order,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost) / o.night_orders, 2) AS cm_before_store_cost,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - c.fixed_store_cost) / o.night_orders, 2) AS cm_per_order,
    ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - c.fixed_store_cost, 2) AS total_cm_inr
FROM sn_cost c
JOIN sn_orders o ON c.store_id = o.store_id
ORDER BY cm_per_order ASC;

-- P3: City x Experiment Group night unit economics (since launch)
SELECT
    city,
    experiment_group,
    COUNT(*) AS night_orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost + packaging_cost), 2) AS avg_var_cost,
    ROUND(AVG(allocated_night_store_cost), 2) AS avg_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY city, experiment_group
ORDER BY city, experiment_group;

-- P4: Weekly night profitability trend (Weeks 9-16)
SELECT
    week_num,
    MIN(order_date_ist) AS week_start,
    MAX(order_date_ist) AS week_end,
    COUNT(*) AS night_orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(allocated_night_store_cost), 2) AS avg_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY week_num
ORDER BY week_num;

-- P5: City x Hour night profitability matrix
SELECT
    city,
    hour_ist,
    COUNT(*) AS night_orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(net_revenue), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost + packaging_cost), 2) AS avg_var_cost,
    ROUND(AVG(allocated_night_store_cost), 2) AS avg_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY city, hour_ist
ORDER BY city, hour_ist;

-- P6: Weekend vs Weekday night unit economics
SELECT
    CASE WHEN is_weekend = 1 THEN 'Weekend (Sat-Sun)' ELSE 'Weekday (Mon-Fri)' END AS day_type,
    COUNT(*) AS night_orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(net_revenue - rider_cost - packaging_cost), 2) AS cm_before_store,
    ROUND(AVG(allocated_night_store_cost), 2) AS avg_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY is_weekend;
