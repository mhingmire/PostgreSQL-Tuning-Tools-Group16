-- Demo step 1 (S01): the workload's status/date query with no supporting index.
-- Look for: Seq Scan on orders, "Rows Removed by Filter: ~166,000", Execution Time ~40-50 ms
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF)
SELECT order_id, customer_id, order_date, total_amount, shipping_region
FROM orders
WHERE order_status = 'RETURNED' AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00'
ORDER BY order_date DESC
LIMIT 100;
