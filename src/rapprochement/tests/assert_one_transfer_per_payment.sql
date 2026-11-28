-- Aucun virement rattache a deux paiements attendus (et inversement) :
-- c'est la garantie "sans associer deux operations differentes".
select 'transfer' as side, cast(trans_id as varchar) as id, count(*) as n
from {{ ref('matches') }} where not is_ambiguous group by trans_id having count(*) > 1
union all
select 'expected', expected_id, count(*)
from {{ ref('matches') }} where not is_ambiguous group by expected_id having count(*) > 1
