SELECT order_id, customer_id, order_date, total_amount
FROM orders
WHERE EXTRACT(YEAR FROM order_date) = 2024
  AND shipping_region = 'WEST'
ORDER BY total_amount DESC
LIMIT 50;
