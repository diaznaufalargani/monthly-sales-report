-- One row per product: this month and last month.
SELECT p.product,
       COALESCE(SUM(CASE WHEN s.month = :month THEN s.quantity END), 0)     AS units,
       COALESCE(SUM(CASE WHEN s.month = :previous THEN s.quantity END), 0)  AS previous_units,
       COALESCE(SUM(CASE WHEN s.month = :month THEN s.net_sales END), 0)    AS net_sales,
       COALESCE(SUM(CASE WHEN s.month = :previous THEN s.net_sales END), 0) AS previous
FROM products p
LEFT JOIN sales s ON s.sku = p.sku AND s.month IN (:month, :previous)
GROUP BY p.sku
ORDER BY net_sales DESC;
