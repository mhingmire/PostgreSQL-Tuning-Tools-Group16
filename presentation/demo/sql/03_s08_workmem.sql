-- Demo step 3 (S08): the "textbook" fix for a sort spilling to disk is more work_mem. Does it work?
-- Look for: "Sort Method: external merge  Disk" at BOTH 4MB and 32MB, and 32MB is not faster.
SET work_mem = '4MB';
EXPLAIN (ANALYZE, COSTS OFF)
SELECT order_id, customer_id, order_status, total_amount, notes
FROM orders ORDER BY total_amount DESC, order_date DESC, notes LIMIT 500 OFFSET 100000;
SET work_mem = '32MB';
EXPLAIN (ANALYZE, COSTS OFF)
SELECT order_id, customer_id, order_status, total_amount, notes
FROM orders ORDER BY total_amount DESC, order_date DESC, notes LIMIT 500 OFFSET 100000;
