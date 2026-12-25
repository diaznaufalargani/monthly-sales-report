-- Units per day for one branch and product, to see when a change started.
SELECT DATE(s.order_time) AS day, SUM(s.quantity) AS units
FROM sales s
JOIN branches b USING (branch)
JOIN products p USING (sku)
WHERE s.month = :month AND b.name = :branch AND p.product = :product
GROUP BY day
ORDER BY day;
