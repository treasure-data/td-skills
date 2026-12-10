WITH base AS (
  SELECT CAST($user AS VARCHAR) AS join_id,
         COUNT(DISTINCT CAST(TRY_CAST($timestamp AS TIMESTAMP) AS DATE)) AS purchase_days
  FROM $transactions_table
  WHERE $valid_id
  GROUP BY 1
), scored AS (
  SELECT DISTINCT CAST($user AS VARCHAR) AS join_id
  FROM $predictions_table
  WHERE $valid_id
), grouped AS (
  SELECT CASE WHEN b.purchase_days = 0 THEN '0 / invalid dates'
              WHEN b.purchase_days = 1 THEN '1'
              WHEN b.purchase_days = 2 THEN '2'
              WHEN b.purchase_days = 3 THEN '3'
              WHEN b.purchase_days <= 5 THEN '4–5'
              WHEN b.purchase_days <= 10 THEN '6–10' ELSE '11+' END AS purchase_day_band,
         CASE WHEN b.purchase_days <= 3 THEN b.purchase_days
              WHEN b.purchase_days <= 5 THEN 4 WHEN b.purchase_days <= 10 THEN 5 ELSE 6 END AS band_order,
         COUNT(*) AS customers, COUNT(s.join_id) AS scored_customers
  FROM base b LEFT JOIN scored s ON b.join_id = s.join_id
  GROUP BY 1, 2
)
SELECT purchase_day_band, customers, scored_customers,
       100.0 * scored_customers / NULLIF(customers, 0) AS coverage_pct
FROM grouped
ORDER BY band_order
