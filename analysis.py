import json
import pandas as pd
import duckdb

# 1. Load raw files
orders = pd.read_csv("orders.csv")
stores = pd.read_csv("stores.csv")
customers = pd.read_csv("customers.csv")
exp = pd.read_csv("experiment_assignment.csv")
rider_cost = pd.read_csv("cost_rider_by_hour.csv")
with open("cost_sheet.json") as f:
    cost_sheet = json.load(f)

# Q11: Raw rows with timestamps stamped in UTC
raw_utc_rows = int(orders["created_at"].astype(str).str.endswith("Z").sum())

# 2. Standardize city names & convert UTC timestamps to IST BEFORE deduplicating
# (Cross-system duplicates exist where legacy_pos logged UTC and app logged IST for the same order_id)
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].astype(str).str.strip().str.lower().map(city_map)

is_utc = orders["created_at"].astype(str).str.endswith("Z")
dt_utc = pd.to_datetime(orders.loc[is_utc, "created_at"], format="ISO8601", utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
dt_ist = pd.to_datetime(orders.loc[~is_utc, "created_at"], format="ISO8601")
orders["created_at_ist"] = pd.concat([dt_utc, dt_ist]).sort_index()

# Q10: Deduplicate on order_id (3,702 duplicate order rows removed; 1,133 exact + 2,569 cross-system)
duplicate_rows_removed = int(orders.duplicated(subset=["order_id"]).sum())
orders_dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()

# 3. Exclude test orders and add time flags
orders_clean = orders_dedup[~orders_dedup["is_test"]].copy()
orders_clean["hour_ist"] = orders_clean["created_at_ist"].dt.hour
orders_clean["date_ist"] = orders_clean["created_at_ist"].dt.date
orders_clean["is_night"] = (orders_clean["hour_ist"] >= 0) & (orders_clean["hour_ist"] < 4)
orders_clean["since_launch"] = orders_clean["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00")

# 4. Run DuckDB SQL queries on cleaned tables
con = duckdb.connect()
con.register("orders_clean", orders_clean)
con.register("stores", stores)
con.register("exp", exp)
con.register("rider_cost", rider_cost)

q1 = con.execute("SELECT COUNT(*) AS cnt FROM orders_clean WHERE status = 'DELIVERED'").fetchone()[0]

q2 = con.execute("""
WITH deliv AS (
    SELECT city_clean, SUM(gmv) AS gross_gmv
    FROM orders_clean
    WHERE status = 'DELIVERED' AND since_launch
    GROUP BY 1
),
refs AS (
    SELECT d.city_clean, SUM(r.gmv) AS refund_gmv
    FROM orders_clean r
    JOIN orders_clean d ON REPLACE(r.order_id, '-R', '') = d.order_id
    WHERE r.status = 'REFUNDED' AND d.status = 'DELIVERED' AND d.since_launch
    GROUP BY 1
)
SELECT d.city_clean,
       ROUND(d.gross_gmv + COALESCE(r.refund_gmv, 0), 2) AS net_gmv
FROM deliv d
LEFT JOIN refs r USING (city_clean)
ORDER BY net_gmv DESC
""").df()

q3_4_5 = con.execute("""
SELECT
    is_night,
    COUNT(*) AS orders,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS order_share_pct,
    ROUND(AVG(gmv), 2) AS aov,
    ROUND(AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 100.0 ELSE 0.0 END), 2) AS on_time_pct
FROM orders_clean
WHERE status = 'DELIVERED' AND since_launch
GROUP BY is_night
""").df()

q6_7 = con.execute("""
WITH launch_days AS (
    SELECT COUNT(DISTINCT date_ist) AS n_days
    FROM orders_clean
    WHERE status = 'DELIVERED' AND since_launch
),
order_cm AS (
    SELECT
        o.city_clean,
        o.is_night,
        0.22 * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - 7.0 AS cm_pre_store
    FROM orders_clean o
    JOIN rider_cost rc ON o.hour_ist = rc.hour
    WHERE o.status = 'DELIVERED' AND o.since_launch
),
city_night_store AS (
    SELECT
        s.city AS city_clean,
        COUNT(*) * (SELECT n_days FROM launch_days) * 2300.0 AS store_cost
    FROM stores s
    WHERE s.night_enabled
    GROUP BY 1
)
SELECT
    o.city_clean,
    COUNT(*) AS night_orders,
    ROUND((SUM(o.cm_pre_store) - MAX(c.store_cost)) / COUNT(*), 2) AS night_cm_per_order
FROM order_cm o
JOIN city_night_store c USING (city_clean)
WHERE o.is_night
GROUP BY 1
ORDER BY night_cm_per_order ASC
""").df()

q8 = con.execute("""
WITH cust_nights AS (
    SELECT customer_id, COUNT(*) AS n_orders
    FROM orders_clean
    WHERE status = 'DELIVERED' AND since_launch AND is_night
    GROUP BY 1
)
SELECT ROUND(AVG(CASE WHEN n_orders >= 2 THEN 100.0 ELSE 0.0 END), 2) AS repeat_rate_pct
FROM cust_nights
""").fetchone()[0]

q9 = con.execute("""
WITH deliv AS (
    SELECT is_night, SUM(gmv) AS gross_gmv
    FROM orders_clean
    WHERE status = 'DELIVERED' AND since_launch
    GROUP BY 1
),
refs AS (
    SELECT d.is_night, ABS(SUM(r.gmv)) AS refunded_gmv
    FROM orders_clean r
    JOIN orders_clean d ON REPLACE(r.order_id, '-R', '') = d.order_id
    WHERE r.status = 'REFUNDED' AND d.status = 'DELIVERED' AND d.since_launch
    GROUP BY 1
)
SELECT d.is_night, ROUND(r.refunded_gmv * 100.0 / d.gross_gmv, 2) AS refund_rate_pct
FROM deliv d
JOIN refs r USING (is_night)
""").df()

q12 = con.execute("""
WITH users AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM exp
    GROUP BY 1
),
night_orders AS (
    SELECT e.experiment_group, COUNT(o.order_id) AS orders
    FROM exp e
    LEFT JOIN orders_clean o
        ON e.customer_id = o.customer_id
       AND o.status = 'DELIVERED'
       AND o.since_launch
       AND o.is_night
    GROUP BY 1
)
SELECT
    u.experiment_group,
    n.orders,
    u.assigned_users,
    ROUND(n.orders * 1.0 / u.assigned_users, 4) AS orders_per_user
FROM users u
JOIN night_orders n USING (experiment_group)
""").df()
