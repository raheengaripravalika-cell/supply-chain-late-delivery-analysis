-- Late rate by product category and by order month.
-- The CTE counts lines per category first; CASE WHEN then buckets
-- small categories into "Other" so the category view stays readable.
-- Months show whether lateness is getting better or worse over time.
WITH category_counts AS (
    SELECT category_name, COUNT(*) AS lines_in_category
    FROM shipments
    GROUP BY category_name
),
labelled AS (
    SELECT s.*,
           CASE WHEN c.lines_in_category >= 1000
                THEN s.category_name
                ELSE 'Other (small categories)' END AS category_segment
    FROM shipments s
    JOIN category_counts c ON c.category_name = s.category_name
)
SELECT 'category' AS level, category_segment AS segment,
       COUNT(*) AS order_lines,
       ROUND(AVG(late_flag) * 100, 2) AS late_pct
FROM labelled
GROUP BY category_segment
UNION ALL
SELECT 'month', order_month,
       COUNT(*),
       ROUND(AVG(late_flag) * 100, 2)
FROM shipments
GROUP BY order_month
ORDER BY level, segment;
