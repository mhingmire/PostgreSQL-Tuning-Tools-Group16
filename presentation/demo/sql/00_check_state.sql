-- Demo step 0: confirm the clean starting state (expect 2 indexes on orders, work_mem 4MB)
SELECT version();
SELECT (SELECT count(*) FROM customers) AS customers, (SELECT count(*) FROM orders) AS orders;
SELECT indexrelid::regclass AS orders_index FROM pg_index WHERE indrelid = 'orders'::regclass;
SHOW work_mem;
