WITH bands(band, band_order) AS (VALUES ('Low', 1), ('Medium', 2), ('High', 3)),
observed AS (
  SELECT $value_band AS value_band, $risk_band AS risk_band,
         COUNT(*) AS customers, SUM($cltv) AS total_predicted_value,
         AVG($cltv) AS mean_cltv, AVG($churn) AS mean_churn
  FROM $predictions_table
  WHERE $valid_value AND $valid_percentile AND $valid_churn
  GROUP BY 1, 2
)
SELECT v.band AS value_band, r.band AS risk_band, COALESCE(o.customers, 0) AS customers,
       COALESCE(o.total_predicted_value, 0.0) AS total_predicted_value, o.mean_cltv, o.mean_churn
FROM bands v CROSS JOIN bands r
LEFT JOIN observed o ON v.band = o.value_band AND r.band = o.risk_band
ORDER BY v.band_order, r.band_order
