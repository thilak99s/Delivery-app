-- ============================================================================
-- Zippto Night Owl — Reproducible SQL Pipeline & 12 Business Question Queries
-- Dialect: DuckDB / PostgreSQL compatible SQL
-- Launch cutoff: 2026-09-28 00:00:00 IST (Week 9)
-- Night window:  00:00 to 03:59:59 IST (hour IN (0,1,2,3))
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Base Cleaned CTE (reused across all queries below)
-- ----------------------------------------------------------------------------
WITH standardized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
        END AS city,
        CASE
            WHEN source_system = 'legacy_pos'
                THEN (CAST(REPLACE(REPLACE(created_at, 'T', ' '), 'Z', '') AS TIMESTAMP) + INTERVAL '5 hours 30 minutes')
            ELSE CAST(created_at AS TIMESTAMP)
        END AS created_at_ist,
        source_system,
        status,
        gmv,
        discount,
        delivery_fee,
        promo_code,
        promised_minutes,
        delivered_minutes,
        is_test,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END) AS rn
    FROM orders
),
deduped AS (
    SELECT * FROM standardized WHERE rn = 1 AND is_test = FALSE
),
refunds AS (
    SELECT
        REPLACE(order_id, '-R', '') AS orig_order_id,
        ABS(SUM(gmv)) AS refund_gmv
    FROM deduped
    WHERE status = 'REFUNDED'
    GROUP BY REPLACE(order_id, '-R', '')
),
delivered_clean AS (
    SELECT
        d.*,
        COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
        EXTRACT(HOUR FROM d.created_at_ist) AS hour_ist,
        CAST(d.created_at_ist AS DATE) AS date_ist,
        CASE WHEN EXTRACT(HOUR FROM d.created_at_ist) BETWEEN 0 AND 3 THEN 1 ELSE 0 END AS is_night,
        CASE WHEN d.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
        CASE WHEN d.delivered_minutes <= d.promised_minutes THEN 1 ELSE 0 END AS on_time,
        c.rider_cost_per_order AS rider_cost,
        7.0 AS packaging_cost,
        (0.22 * (d.gmv - d.discount) + d.delivery_fee) AS net_revenue
    FROM deduped d
    LEFT JOIN refunds r ON d.order_id = r.orig_order_id
    LEFT JOIN cost_rider_by_hour c ON EXTRACT(HOUR FROM d.created_at_ist) = c.hour
    WHERE d.status = 'DELIVERED'
)
-- Select individual question queries below (replace final SELECT as needed)

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders_all_16w
FROM delivered_clean;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(gmv - refund_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(gmv - refund_gmv) DESC) AS city_rank
FROM delivered_clean
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%).
SELECT
    SUM(is_night) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_order_share_pct
FROM delivered_clean
WHERE since_launch = 1;

-- Q4: Average order value (GMV) of night and day orders since launch.
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM delivered_clean
WHERE since_launch = 1
GROUP BY is_night;

-- Q5: On-time % (delivered within promised minutes) for night and day orders since launch.
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
    ROUND(100.0 * AVG(on_time), 2) AS on_time_pct
FROM delivered_clean
WHERE since_launch = 1
GROUP BY is_night;

-- Q6: Contribution margin per order for night and day orders since launch
--     (including ALL night-enabled store-nights, even with 0 orders).
WITH night_store_cost AS (
    SELECT
        COUNT(*) * 56 * 2300.0 AS total_night_store_cost
    FROM stores
    WHERE night_enabled = TRUE
)
SELECT
    CASE WHEN d.is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS orders,
    ROUND(AVG(d.net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(d.rider_cost), 2) AS rider_cost_per_order,
    ROUND(AVG(d.packaging_cost), 2) AS pkg_cost_per_order,
    ROUND(
        CASE WHEN d.is_night = 1 THEN MAX(n.total_night_store_cost) / COUNT(*) ELSE 0.0 END, 2
    ) AS night_store_cost_per_order,
    ROUND(
        (SUM(d.net_revenue - d.rider_cost - d.packaging_cost)
         - CASE WHEN d.is_night = 1 THEN MAX(n.total_night_store_cost) ELSE 0.0 END)
        / COUNT(*), 2
    ) AS contribution_margin_per_order
FROM delivered_clean d
CROSS JOIN night_store_cost n
WHERE d.since_launch = 1
GROUP BY d.is_night;

-- Q7: Which city has the most negative contribution margin per night order?
WITH city_night_store_cost AS (
    SELECT city, COUNT(*) * 56 * 2300.0 AS store_cost
    FROM stores
    WHERE night_enabled = TRUE
    GROUP BY city
)
SELECT
    d.city,
    COUNT(*) AS night_orders,
    ROUND(
        (SUM(d.net_revenue - d.rider_cost - d.packaging_cost) - MAX(sc.store_cost))
        / COUNT(*), 2
    ) AS cm_per_night_order
FROM delivered_clean d
JOIN city_night_store_cost sc ON d.city = sc.city
WHERE d.since_launch = 1 AND d.is_night = 1
GROUP BY d.city
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate (% of customers with >=1 night order who placed >=2).
WITH user_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered_clean
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_1plus_night_orders,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS customers_2plus_night_orders,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM user_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered_clean
WHERE since_launch = 1
GROUP BY is_night;

-- Q10: How many duplicate order rows did you remove?
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM orders;

-- Q11: How many raw rows have timestamps in UTC?
SELECT COUNT(*) AS raw_utc_rows
FROM orders
WHERE source_system = 'legacy_pos';

-- Q12: Experiment — night orders per assigned user (free_delivery vs control) and % lift.
WITH grp_users AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
grp_orders AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS night_orders
    FROM delivered_clean d
    JOIN experiment_assignment e ON d.customer_id = e.customer_id
    WHERE d.since_launch = 1 AND d.is_night = 1
    GROUP BY e.experiment_group
)
SELECT
    u.experiment_group,
    u.assigned_users,
    o.night_orders,
    ROUND(1.0 * o.night_orders / u.assigned_users, 4) AS night_orders_per_user
FROM grp_users u
JOIN grp_orders o ON u.experiment_group = o.experiment_group;
