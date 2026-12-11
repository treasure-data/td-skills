-- Transactions for CLTV: one row per positive purchase. cltv_launch.dig builds
-- ${sink_database}.${transactions_table} from this query on every run.
--
-- This is an example. Rewrite it for the project in Phase 3: which source tables are used
-- (UNION ALL when purchases live in several), the purchase rule (order status, channels),
-- refund netting, and the grain (order or order line). The three output columns are named by
-- config.yml (user_column, amount_column, timestamp_column); keep those aliases.
-- Amounts must be positive. Store UTC purchase times as date-time strings:
-- Treasure Data tables cannot persist a native Trino TIMESTAMP column.
SELECT
  CAST(customer_id AS VARCHAR)            AS "${user_column}",
  CAST(order_amount AS DOUBLE)            AS "${amount_column}",
  td_time_format(time, 'yyyy-MM-dd HH:mm:ss', 'UTC') AS "${timestamp_column}"
FROM ${source_table}
WHERE customer_id IS NOT NULL
  AND order_amount > 0
