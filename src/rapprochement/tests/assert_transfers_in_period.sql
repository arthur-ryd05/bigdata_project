-- Le releve silver ne contient que la periode annoncee.
select trans_id, trans_date
from {{ ref('stg_transfers') }}
where trans_date not between cast('{{ var("period_start") }}' as date)
                         and cast('{{ var("period_end") }}' as date)
