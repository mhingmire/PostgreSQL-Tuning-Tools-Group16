-- Demo step 5 (S07): the join no tool diagnosed. Same query, with and without the ::TEXT cast.
-- Look for: Hash Join + Seq Scan on orders (cast) vs Nested Loop + Index Scan using idx_orders_customer_id
EXPLAIN (ANALYZE, COSTS OFF)
SELECT c.customer_id, c.segment, COUNT(o.order_id) AS total_orders, SUM(o.total_amount) AS total_spent
FROM customers c JOIN orders o ON c.customer_id::TEXT = o.customer_id::TEXT
WHERE c.segment = 'VIP' AND o.order_status = 'DELIVERED'
GROUP BY c.customer_id, c.segment ORDER BY total_spent DESC LIMIT 50;
EXPLAIN (ANALYZE, COSTS OFF)
SELECT c.customer_id, c.segment, COUNT(o.order_id) AS total_orders, SUM(o.total_amount) AS total_spent
FROM customers c JOIN orders o ON c.customer_id = o.customer_id
WHERE c.segment = 'VIP' AND o.order_status = 'DELIVERED'
GROUP BY c.customer_id, c.segment ORDER BY total_spent DESC LIMIT 50;
