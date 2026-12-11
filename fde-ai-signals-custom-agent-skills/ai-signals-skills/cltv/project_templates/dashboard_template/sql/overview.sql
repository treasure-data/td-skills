WITH input_summary AS (
  SELECT COUNT(*) AS purchases,
         COUNT(DISTINCT $user) FILTER (WHERE $valid_id) AS customers_in_transactions,
         CAST(MIN(TRY_CAST($timestamp AS TIMESTAMP)) AS VARCHAR) AS first_purchase_utc,
         CAST(MAX(TRY_CAST($timestamp AS TIMESTAMP)) AS VARCHAR) AS last_purchase_utc,
         DATE_DIFF('month', MIN(TRY_CAST($timestamp AS TIMESTAMP)), MAX(TRY_CAST($timestamp AS TIMESTAMP))) AS history_months,
         DATE_DIFF('day', CAST(MAX(TRY_CAST($timestamp AS TIMESTAMP)) AS DATE), CURRENT_DATE) AS days_since_last_purchase,
         CAST(CURRENT_DATE AS VARCHAR) AS checked_date,
         COUNT_IF(NOT ($valid_id)) AS input_bad_ids,
         COUNT_IF($amount IS NULL OR NOT is_finite(CAST($amount AS DOUBLE)) OR $amount <= 0) AS input_bad_amounts,
         COUNT_IF(TRY_CAST($timestamp AS TIMESTAMP) IS NULL) AS input_bad_timestamps
  FROM $transactions_table
), prediction_summary AS (
  SELECT COUNT(*) AS prediction_rows,
         COUNT(DISTINCT $user) FILTER (WHERE $valid_id) AS scored_customers,
         COUNT_IF($valid_value) AS valid_value_rows,
         COUNT_IF(NOT ($valid_id)) AS missing_prediction_ids,
         COUNT_IF($valid_id) - COUNT(DISTINCT $user) FILTER (WHERE $valid_id) AS duplicate_prediction_rows,
         COUNT_IF($cltv IS NULL OR NOT is_finite($cltv)) AS invalid_cltv,
         COUNT_IF($cltv < 0) AS negative_cltv,
         COUNT_IF(NOT ($valid_percentile)) AS invalid_percentiles,
         $invalid_churn_count AS invalid_churn,
         SUM($cltv) FILTER (WHERE $valid_value) AS total_predicted_value,
         AVG($cltv) FILTER (WHERE $valid_value) AS mean_cltv,
         MIN($cltv) FILTER (WHERE $valid_value) AS min_cltv,
         MAX($cltv) FILTER (WHERE $valid_value) AS max_cltv,
         TD_TIME_FORMAT(MIN(time), 'yyyy-MM-dd HH:mm:ss', 'UTC') AS score_write_time_min_utc,
         TD_TIME_FORMAT(MAX(time), 'yyyy-MM-dd HH:mm:ss', 'UTC') AS score_write_time_max_utc
  FROM $predictions_table
), input_ids AS (
  SELECT DISTINCT CAST($user AS VARCHAR) AS join_id FROM $transactions_table WHERE $valid_id
), prediction_ids AS (
  SELECT DISTINCT CAST($user AS VARCHAR) AS join_id FROM $predictions_table WHERE $valid_id
), orphans AS (
  SELECT COUNT(*) AS orphan_prediction_customers
  FROM prediction_ids p LEFT JOIN input_ids i ON p.join_id = i.join_id
  WHERE i.join_id IS NULL
)
SELECT i.*, p.*, 100.0 * p.scored_customers / NULLIF(i.customers_in_transactions, 0) AS coverage_pct,
       o.orphan_prediction_customers
FROM input_summary i CROSS JOIN prediction_summary p CROSS JOIN orphans o
