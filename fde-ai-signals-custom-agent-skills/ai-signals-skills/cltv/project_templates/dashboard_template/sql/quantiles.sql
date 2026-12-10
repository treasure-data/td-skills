SELECT APPROX_PERCENTILE($cltv, 0.01) AS p1,
       APPROX_PERCENTILE($cltv, 0.10) AS p10,
       APPROX_PERCENTILE($cltv, 0.25) AS p25,
       APPROX_PERCENTILE($cltv, 0.50) AS p50,
       APPROX_PERCENTILE($cltv, 0.75) AS p75,
       APPROX_PERCENTILE($cltv, 0.90) AS p90,
       APPROX_PERCENTILE($cltv, 0.95) AS p95,
       APPROX_PERCENTILE($cltv, 0.99) AS p99
FROM $predictions_table
WHERE $valid_value
