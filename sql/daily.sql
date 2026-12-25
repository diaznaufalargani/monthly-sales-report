-- Net sales per day of the month.
SELECT DATE(order_time) AS day, SUM(net_sales) AS net_sales, COUNT(DISTINCT order_id) AS orders
FROM sales
WHERE month = :month
GROUP BY day
ORDER BY day;
