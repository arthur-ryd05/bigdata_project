-- Deux implementations independantes de bronze -> silver du releve :
-- Hop (src/hop/pipelines/silver-transfers.hpl) et dbt (stg_transfers).
-- Elles doivent donner exactement les memes lignes.
--   duckdb -c "SET VARIABLE lake = 's3://$KUBERNETES_NAMESPACE/gr05/rapprochement';" -f src/verification/compare_hop_dbt.sql
CREATE OR REPLACE TEMP VIEW hop AS
SELECT trans_id::BIGINT AS trans_id, account_id::BIGINT AS account_id, trans_date::DATE AS trans_date,
       round(amount::DOUBLE, 2) AS amount, nullif(trim(k_symbol), '') AS k_symbol, bank, account
FROM read_parquet(getvariable('lake') || '/silver/hop/transfers*.parquet');

CREATE OR REPLACE TEMP VIEW dbt AS
SELECT trans_id::BIGINT AS trans_id, account_id::BIGINT AS account_id, trans_date,
       round(amount::DOUBLE, 2) AS amount, k_symbol, bank, account
FROM read_parquet(getvariable('lake') || '/silver/stg_transfers.parquet');

SELECT 'hop' AS source, count(*) AS rows_, count(DISTINCT trans_id) AS ids, round(sum(amount), 2) AS total_amount,
       min(trans_date) AS first_day, max(trans_date) AS last_day, count(k_symbol) AS with_k_symbol
FROM hop
UNION ALL
SELECT 'dbt', count(*), count(DISTINCT trans_id), round(sum(amount), 2), min(trans_date), max(trans_date), count(k_symbol)
FROM dbt;

-- Lignes presentes d'un seul cote : 0 attendu dans les deux sens.
SELECT 'only_in_hop' AS side, count(*) AS rows_ FROM (FROM hop EXCEPT FROM dbt)
UNION ALL
SELECT 'only_in_dbt', count(*) FROM (FROM dbt EXCEPT FROM hop);
