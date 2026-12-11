WITH bands(risk_band, band_order) AS (VALUES ('Low', 1), ('Medium', 2), ('High', 3)),
observed AS (
  SELECT $risk_band AS risk_band, COUNT(*) AS customers,
         SUM($cltv) AS total_predicted_value, AVG($churn) AS mean_churn
  FROM $predictions_table
  WHERE $valid_value AND $valid_churn
  GROUP BY 1
)
SELECT b.risk_band, COALESCE(o.customers, 0) AS customers,
       COALESCE(o.total_predicted_value, 0.0) AS total_predicted_value, o.mean_churn
FROM bands b LEFT JOIN observed o ON b.risk_band = o.risk_band
ORDER BY b.band_order
