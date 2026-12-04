SELECT c.region, o.order_status, COUNT(*) AS cnt, SUM(o.total_amount) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.region, o.order_status
ORDER BY revenue DESC;
