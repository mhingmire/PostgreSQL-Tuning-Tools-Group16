-- Demo step 2 (S01): the fix pgMustard's "Index Potential" tip points to, then the same query again.
-- Look for: Index Scan using idx_orders_status_date, no Sort node, Execution Time ~1 ms
CREATE INDEX idx_orders_status_date ON orders (order_status, order_date DESC);
ANALYZE orders;
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF)
SELECT order_id, customer_id, order_date, total_amount, shipping_region
FROM orders
WHERE order_status = 'RETURNED' AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00'
ORDER BY order_date DESC
LIMIT 100;
