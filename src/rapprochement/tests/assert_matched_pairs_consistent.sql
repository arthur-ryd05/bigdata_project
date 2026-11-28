-- Une paire appariee doit concerner le meme compte emetteur et le meme mois.
select r.expected_id
from {{ ref('reconciliation') }} as r
join {{ ref('stg_transfers') }} as t on t.trans_id = r.trans_id
where r.account_id <> t.account_id or r.expected_month <> t.trans_month
