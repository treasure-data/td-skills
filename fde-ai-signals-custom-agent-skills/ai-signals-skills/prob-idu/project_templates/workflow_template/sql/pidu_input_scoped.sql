-- AI Signals pidu requires each ${id_col} value to be unique within a shard, but merge_blocks.sql keeps
-- every block membership (an ID can sit in several blocks). Scope each row's ID to its block:
--   <id>~<block_key>
-- prob_final_merge.sql merges clusters by SPLIT_PART(${id_col}, '~', 1) (union-find) and writes the base ID,
-- so dedupe_${output_table} holds the original IDs. The per-ID dedup step in the launch workflow is skipped
-- automatically because every scoped ID is unique.
-- ${id_col} values must not contain '~' (checked by +check_id_separator in the launch workflow).
--
-- PROJECT OPTION: when ${id_col} is a composite of a canonical ID plus attributes (e.g. canonical_$email),
-- put the canonical part first so clusters merge at canonical level and the final table holds raw canonical IDs:
--   CONCAT(SPLIT_PART(${id_col}, '_$', 1), '~', ${id_col}, '~', ${block_key_col})
select
  ${block_key_col},
  concat(cast(${id_col} as varchar), '~', ${block_key_col}) as ${id_col},
  ${td.last_results.column_list},
  rnk
from ${blocking_table}
