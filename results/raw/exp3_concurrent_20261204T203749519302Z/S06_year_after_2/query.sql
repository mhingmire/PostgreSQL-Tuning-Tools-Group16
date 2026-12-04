SELECT order_id, customer_id, order_date, total_amount
FROM orders
WHERE order_date >= TIMESTAMPTZ '2024-01-01 00:00:00+00' AND order_date < TIMESTAMPTZ '2025-01-01 00:00:00+00'
  AND shipping_region = 'WEST'
ORDER BY total_amount DESC
LIMIT 50;
