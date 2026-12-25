-- Sales, orders and target per month, with the change from the month before.
-- Sales and targets are summed separately, so a target is never repeated per sale.
WITH sold AS (
    SELECT month, SUM(net_sales) AS net_sales, COUNT(DISTINCT order_id) AS orders
    FROM sales
    GROUP BY month
),
goal AS (
    SELECT month, SUM(target) AS target
    FROM targets
    GROUP BY month
)
SELECT s.month,
       s.net_sales,
       g.target,
       s.orders,
       1.0 * s.net_sales / s.orders                                   AS average_order,
       1.0 * s.net_sales / g.target                                   AS achievement,
       1.0 * s.net_sales / LAG(s.net_sales) OVER (ORDER BY s.month) - 1 AS change
FROM sold s
JOIN goal g USING (month)
WHERE s.month <= :month
ORDER BY s.month;
