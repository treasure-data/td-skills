WITH binned AS (
  SELECT $bin_index AS bin_index, $cltv AS predicted_value
  FROM $predictions_table
  WHERE $valid_value
)
SELECT bin_index, $bin_label AS bin_label,
       COUNT(*) AS customers, SUM(predicted_value) AS total_predicted_value
FROM binned
GROUP BY 1, 2
ORDER BY 1
