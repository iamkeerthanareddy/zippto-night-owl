1) Delivered orders (all 16 weeks): 316,981
Query: SELECT COUNT(*) FROM orders_clean WHERE status = 'DELIVERED';

2) Net GMV by city since launch (ranked): 1. Bengaluru: ₹32,123,771.74; 2. Mumbai: ₹29,164,027.49; 3. Gurugram: ₹17,017,372.66; 4. Hyderabad: ₹16,815,852.52
Query: SELECT d.city_clean, ROUND(SUM(d.gmv) + COALESCE(SUM(r.gmv), 0), 2) AS net_gmv FROM orders_clean d LEFT JOIN orders_clean r ON REPLACE(r.order_id, '-R', '') = d.order_id AND r.status = 'REFUNDED' WHERE d.status = 'DELIVERED' AND d.since_launch GROUP BY 1 ORDER BY 2 DESC;

3) Night order share since launch: 16.89% (29,343 of 173,726)
Query: SELECT ROUND(AVG(CASE WHEN is_night THEN 100.0 ELSE 0.0 END), 2) FROM orders_clean WHERE status = 'DELIVERED' AND since_launch;

4) Average order value (GMV) since launch: Night ₹475.08; Day ₹575.30
Query: SELECT is_night, ROUND(AVG(gmv), 2) AS aov FROM orders_clean WHERE status = 'DELIVERED' AND since_launch GROUP BY 1;

5) On-time % since launch: Night 80.31%; Day 66.58%
Query: SELECT is_night, ROUND(AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 100.0 ELSE 0.0 END), 2) FROM orders_clean WHERE status = 'DELIVERED' AND since_launch GROUP BY 1;

6) Contribution margin per order since launch: Night -₹21.52; Day +₹97.17
Query: SELECT is_night, ROUND((SUM(0.22*(gmv - discount) + delivery_fee - rider_cost - 7.0) - CASE WHEN is_night THEN 8962300.0 ELSE 0 END) / COUNT(), 2) FROM deliv_launch GROUP BY 1;

7) Most negative night contribution margin per order by city: Hyderabad (-₹52.14/order); Gurugram (-₹50.65), Mumbai (-₹9.41), Bengaluru (-₹1.77)
Query: SELECT city_clean, ROUND((SUM(cm_pre_store) - (n_stores * 56 * 2300.0)) / COUNT(*), 2) FROM night_deliv GROUP BY 1 ORDER BY 2 ASC;

8) Night repeat rate (2+ night orders since launch): 85.72% (7,687 of 8,968)
Query: SELECT ROUND(AVG(CASE WHEN cnt >= 2 THEN 100.0 ELSE 0.0 END), 2) FROM (SELECT customer_id, COUNT(*) AS cnt FROM orders_clean WHERE status = 'DELIVERED' AND since_launch AND is_night GROUP BY 1);

9) Refund rate since launch: Night 2.72%; Day 1.81%
Query: SELECT d.is_night, ROUND(ABS(SUM(r.gmv)) * 100.0 / SUM(d.gmv), 2) FROM orders_clean d JOIN orders_clean r ON REPLACE(r.order_id, '-R', '') = d.order_id WHERE d.status = 'DELIVERED' AND d.since_launch AND r.status = 'REFUNDED' GROUP BY 1;

10)Duplicate order rows removed: 3,702
Query: SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders;

11) Raw rows with UTC timestamps: 102,224
Query: SELECT COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z';

12) Experiment (night orders per assigned user & lift): Free delivery 0.7467 vs Control 0.6501 (+14.85% lift)
Query: SELECT e.experiment_group, ROUND(COUNT(o.order_id) * 1.0 / COUNT(DISTINCT e.customer_id), 4) FROM exp e LEFT JOIN orders_clean o ON e.customer_id = o.customer_id AND o.status = 'DELIVERED' AND o.since_launch AND o.is_night GROUP BY 1;

