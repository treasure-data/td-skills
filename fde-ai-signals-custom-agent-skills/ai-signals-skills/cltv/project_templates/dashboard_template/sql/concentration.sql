WITH ranked AS (
  SELECT $cltv AS predicted_value,
         ROW_NUMBER() OVER (ORDER BY $cltv DESC, CAST($user AS VARCHAR) ASC) AS value_rank,
         COUNT(*) OVER () AS n,
         SUM($cltv) OVER () AS total_value
  FROM $predictions_table
  WHERE $valid_value
), cuts(top_pct) AS (VALUES (1), (5), (10), (20))
SELECT c.top_pct, COUNT(*) AS customers, SUM(r.predicted_value) AS predicted_value,
       100.0 * SUM(r.predicted_value) / NULLIF(MAX(r.total_value), 0) AS value_share_pct
FROM cuts c JOIN ranked r ON r.value_rank <= CAST(CEIL(r.n * c.top_pct / 100.0) AS BIGINT)
GROUP BY c.top_pct
ORDER BY c.top_pct
