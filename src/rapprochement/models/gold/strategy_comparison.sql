{{ config(location=lake_path('gold', 'strategy_comparison')) }}
-- Alternative ecartee, mesuree : que donnerait un appariement sur une cle plus pauvre ?
-- Pour chaque cle, part des paiements attendus avec un candidat unique, avec plusieurs
-- candidats, et nombre d'appariements uniques qui different de l'appariement retenu par
-- la cascade (= deux operations differentes associees a tort).
{% set strategies = {
    'S1_full_key':          [['account_id','account_id'], ['bank_to','bank'], ['account_to','account'], ['amount','amount']],
    'S2_account_amount':    [['account_id','account_id'], ['amount','amount']],
    'S3_beneficiary_amount':[['bank_to','bank'], ['account_to','account'], ['amount','amount']],
    'S4_amount_only':       [['amount','amount']],
} %}
with expected as (select * from {{ ref('expected_payments') }}),
transfers as (select * from {{ ref('stg_transfers') }}),
truth as (select expected_id, trans_id from {{ ref('matches') }} where not is_ambiguous),
{% for name, keys in strategies.items() %}
{{ name }} as (
    with c as (
        {{ match_pass('expected', 'transfers', keys + [['expected_month','trans_month']], name) }}
    )
    select
        '{{ name }}'                                                       as strategy,
        (select count(*) from expected)                                    as expected_payments,
        count(distinct expected_id) filter (where not is_ambiguous)        as unique_matches,
        count(distinct expected_id) filter (where is_ambiguous)            as ambiguous_payments,
        count(*) filter (where not is_ambiguous and not exists (
            select 1 from truth where truth.expected_id = c.expected_id and truth.trans_id = c.trans_id
        ))                                                                 as wrong_unique_matches
    from c
){% if not loop.last %},{% endif %}
{% endfor %}
{% for name in strategies %}
select * from {{ name }}{% if not loop.last %} union all{% endif %}
{% endfor %}
