{{ config(location=lake_path('gold', 'data_quality_issues', 'csv'), format='csv') }}
-- Problemes de qualite mesures sur les donnees brutes, avec le nombre de lignes touchees
-- et le traitement applique (section "qualite des donnees" du rapport).
with o as (select * from {{ source('bronze', 'order') }}),
t as (select * from {{ source('bronze', 'trans') }}),
a as (select * from {{ source('bronze', 'account') }}),
l as (select * from {{ source('bronze', 'loan') }}),
pairs as (
    select so.k_symbol as order_k, st.k_symbol as trans_k
    from {{ ref('reconciliation') }} as r
    join {{ ref('stg_orders') }} as so using (order_id)
    join {{ ref('stg_transfers') }} as st using (trans_id)
)
select 'k_symbol_blank_space' as issue, 'trans' as file, count(*) as affected_rows,
       'chaine '' '' au lieu de vide : trim + nullif' as treatment
from t where k_symbol = ' '
union all select 'k_symbol_missing', 'trans', count(*), 'champ absent : nul, comme la chaine vide' from t where k_symbol is null or k_symbol = ''
union all select 'k_symbol_blank_space', 'order', count(*), 'trim + nullif, type de paiement "unspecified"' from o where k_symbol = ' '
union all select 'k_symbol_order_vs_statement_mismatch', 'order+trans', count(*),
       'non utilise dans la cle d''appariement' from pairs where order_k is not null and trans_k is distinct from order_k
union all select 'account_without_leading_zeros', 'trans', count(*), 'lpad a 8 chiffres' from t where length(trim(account)) < 8
union all select 'account_without_leading_zeros', 'order', count(*), 'lpad a 8 chiffres' from o where length(trim(account_to)) < 8
union all select 'two_digit_year_date', 'trans+account+loan',
       (select count(*) from t) + (select count(*) from a) + (select count(*) from l),
       'strptime(''19''||date) : toutes les dates sont 1993-1998'
union all select 'duplicate_trans_id', 'trans', count(*) - count(distinct trans_id), 'dedoublonnage par trans_id' from t
union all select 'leasing_order_never_in_statement', 'order', count(*),
       'statut missing, cause leasing_never_in_statement, transmis' from o where trim(k_symbol) = 'LEASING'
union all select 'loan_order_without_loan_record', 'order', count(*), 'cause dediee, transmis'
from o where trim(k_symbol) = 'UVER' and account_id not in (select account_id from l)
