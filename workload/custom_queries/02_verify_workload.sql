-- P3 preflight: read-only checks for the existing benchmark workload.
-- Run with psql -v ON_ERROR_STOP=1 before benchmarking.
DO $$
BEGIN
    IF (SELECT count(*) FROM customers) <> 20000 OR
       (SELECT count(*) FROM orders) <> 500000 THEN
        RAISE EXCEPTION 'Expected clean seed: 20,000 customers and 500,000 orders';
    END IF;
    IF (SELECT min(customer_id) FROM customers) <> 1 OR
       (SELECT max(customer_id) FROM customers) <> 20000 THEN
        RAISE EXCEPTION 'Customer IDs must span 1..20000 for pgbench random lookup';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM customers WHERE email='customer12345@tuninglab-demo.example') THEN
        RAISE EXCEPTION 'Q4 target email missing';
    END IF;
END $$;
SELECT order_status, count(*) FROM orders GROUP BY order_status ORDER BY order_status;
SELECT count(*) AS q1_matching_orders FROM orders WHERE order_status='RETURNED' AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00';
SELECT count(*) AS vip_customers FROM customers WHERE segment='VIP';
SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='public' AND tablename IN ('customers','orders') ORDER BY tablename,indexname;
