-- Conservation : chaque virement du releve est soit apparie, soit "inattendu".
with t as (select count(*) as n from {{ ref('stg_transfers') }}),
m as (select count(distinct trans_id) as n from {{ ref('matches') }} where not is_ambiguous),
u as (select count(*) as n from {{ ref('unexpected_transfers') }})
select t.n as transfers, m.n as matched, u.n as unexpected
from t, m, u
where t.n <> m.n + u.n
