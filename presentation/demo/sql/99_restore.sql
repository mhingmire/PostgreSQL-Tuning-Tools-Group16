-- Demo cleanup: return to the clean state (expect only orders_pkey and idx_orders_customer_id)
DROP INDEX IF EXISTS idx_orders_status_date;
DROP INDEX IF EXISTS idx_orders_amount_date;
RESET work_mem;
ANALYZE orders;
SELECT indexrelid::regclass AS orders_index FROM pg_index WHERE indrelid = 'orders'::regclass;
