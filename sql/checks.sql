-- Loaded sales next to the finance recap.
SELECT f.month, SUM(s.net_sales) AS loaded, f.net_sales AS finance, SUM(s.net_sales) - f.net_sales AS difference
FROM finance_recap f
JOIN sales s USING (month)
WHERE f.month <= :month
GROUP BY f.month
ORDER BY f.month;
