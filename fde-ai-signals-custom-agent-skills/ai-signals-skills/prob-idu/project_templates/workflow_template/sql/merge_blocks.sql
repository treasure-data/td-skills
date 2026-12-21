-- Keeps every block membership: an ID stays in each block it was assigned to, so every candidate
-- pair from blocking shares at least one block and reaches similarity scoring. (Keeping each ID only
-- in its lowest-rnk block split ~20% of candidate pairs.) An ID can therefore appear in several blocks;
-- ml_prob_ai_signal.dig scopes IDs to their block before calling pidu (sql/pidu_input_scoped.sql).
-- Blocks larger than ${max_ids_per_block} are split into sub-blocks of that size (pairs that land in
-- different sub-blocks of one block are only compared if they also share another block).
with members as (
    select
        block_key,
        ${id_col},
        ${td.last_results.column_list},
        row_number() over (
            partition by block_key, ${id_col}
            order by rnk asc
        ) as dup_num
    from ${blocking_table}
),
deduplicated_blocks as (
    select
        block_key,
        ${id_col},
        ${td.last_results.column_list}
    from members
    where dup_num = 1
),
sized_blocks as (
    select
        block_key,
        ${id_col},
        ${td.last_results.column_list},
        count(*) over (partition by block_key) as block_size,
        row_number() over (partition by block_key order by ${id_col}) as block_position
    from deduplicated_blocks
),
split_large_blocks as (
    select
        case
            when block_size <= ${max_ids_per_block} then block_key
            else block_key || '_' || cast(cast(ceiling(cast(block_position as double) / ${max_ids_per_block}) as bigint) as varchar)
        end as new_block_key,
        ${id_col},
        ${td.last_results.column_list}
    from sized_blocks
)
select
    new_block_key as block_key,
    ${id_col},
    ${td.last_results.column_list},
    rank() over (order by new_block_key) as rnk
from split_large_blocks
