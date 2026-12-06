-- Demo step 4 (S08): avoid the sort instead, with an index that returns rows already in order.
-- Look for: Incremental Sort over Index Scan using idx_orders_amount_date, no "Disk", about half the time
SET work_mem = '4MB';
CREATE INDEX idx_orders_amount_date ON orders (total_amount DESC, order_date DESC);
ANALYZE orders;
EXPLAIN (ANALYZE, COSTS OFF)
SELECT order_id, customer_id, order_status, total_amount, notes
FROM orders ORDER BY total_amount DESC, order_date DESC, notes LIMIT 500 OFFSET 100000;
