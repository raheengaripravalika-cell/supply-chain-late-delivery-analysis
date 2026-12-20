-- Late-delivery rate by shipping mode.
-- The shipments table already excludes cancelled lines, so the
-- denominator is "lines that were actually shipped".
-- AVG(late_flag) works as a percentage because late_flag is 1/0.
SELECT
    shipping_mode,
    COUNT(*)                                   AS order_lines,
    SUM(late_flag)                             AS late_lines,
    ROUND(AVG(late_flag) * 100, 2)             AS late_pct,
    ROUND(AVG(CASE WHEN late_flag = 1 THEN delay_days END), 2)
                                               AS avg_delay_days,
    ROUND(SUM(CASE WHEN late_flag = 1 THEN sales ELSE 0 END), 2)
                                               AS late_sales
FROM shipments
GROUP BY shipping_mode
ORDER BY late_pct DESC;
