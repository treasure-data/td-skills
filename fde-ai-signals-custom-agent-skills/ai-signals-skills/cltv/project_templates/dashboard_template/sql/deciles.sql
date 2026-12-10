SELECT CAST(LEAST(FLOOR($percentile / 10.0), 9) AS INTEGER) + 1 AS decile,
       COUNT(*) AS customers, AVG($cltv) AS mean_cltv,
       SUM($cltv) AS total_predicted_value, $mean_churn AS mean_churn
FROM $predictions_table
WHERE $valid_value AND $valid_percentile
GROUP BY 1
ORDER BY 1
