-- Which branch and product pairs explain the change from last month?
WITH pairs AS (
    SELECT b.name AS branch, p.product,
           SUM(CASE WHEN s.month = :month THEN s.net_sales ELSE 0 END)    AS net_sales,
           SUM(CASE WHEN s.month = :previous THEN s.net_sales ELSE 0 END) AS previous
    FROM sales s
    JOIN branches b USING (branch)
    JOIN products p USING (sku)
    WHERE s.month IN (:month, :previous)
    GROUP BY b.branch, p.sku
)
SELECT branch, product, net_sales, previous, net_sales - previous AS change
FROM pairs
ORDER BY change;
