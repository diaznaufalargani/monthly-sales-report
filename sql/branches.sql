-- One row per branch: this month, last month and target, furthest from target first.
-- The sum has its own step. Sorting by net_sales in one query would sort by a single
-- sales line, because the column and the total share a name.
WITH sold AS (
    SELECT branch,
           SUM(CASE WHEN month = :month THEN net_sales ELSE 0 END)    AS this_month,
           SUM(CASE WHEN month = :previous THEN net_sales ELSE 0 END) AS last_month,
           COUNT(DISTINCT CASE WHEN month = :month THEN order_id END) AS orders
    FROM sales
    WHERE month IN (:month, :previous)
    GROUP BY branch
)
SELECT b.name AS branch,
       b.city,
       COALESCE(s.this_month, 0) AS net_sales,
       COALESCE(s.last_month, 0) AS previous,
       t.target,
       COALESCE(s.orders, 0)     AS orders
FROM branches b
JOIN targets t ON t.branch = b.branch AND t.month = :month
LEFT JOIN sold s ON s.branch = b.branch
ORDER BY 1.0 * COALESCE(s.this_month, 0) / t.target;
