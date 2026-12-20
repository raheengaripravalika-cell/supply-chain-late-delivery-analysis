-- Late rate by market and by order region, stacked with UNION ALL.
-- "level" tells us which grouping each row belongs to, so one
-- output table can feed both the market chart and region table.
SELECT 'market' AS level, market AS segment,
       COUNT(*) AS order_lines,
       ROUND(AVG(late_flag) * 100, 2) AS late_pct
FROM shipments
GROUP BY market
UNION ALL
SELECT 'region', order_region,
       COUNT(*),
       ROUND(AVG(late_flag) * 100, 2)
FROM shipments
GROUP BY order_region
ORDER BY level, late_pct DESC;
