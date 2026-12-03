#!/usr/bin/env bash
# Pipeline complet depuis le service vscode-pyspark d'Onyxia :
#   extraction -> bronze S3 -> dbt build (silver + gold sur S3) -> verification independante.
# Chaque etape est idempotente : relancer le script reprend tout sans effet de bord.
#   bash src/run_pipeline.sh            # tout
#   bash src/run_pipeline.sh dbt        # seulement dbt build
#   bash src/run_pipeline.sh verify     # seulement la verification
set -euo pipefail
cd "$(dirname "$0")/.."

export LAB_BUCKET_NAME="${LAB_BUCKET_NAME:-${KUBERNETES_NAMESPACE:?KUBERNETES_NAMESPACE absent}}"
export LAKE_ROOT="${LAKE_ROOT:-s3://$LAB_BUCKET_NAME/gr05/rapprochement}"
DBT=(uv run dbt --no-use-colors)
DBT_DIRS=(--project-dir src/rapprochement --profiles-dir src/rapprochement)
STEP="${1:-all}"
log() { echo "[$(date -u +%FT%TZ)] [${KUBERNETES_NAMESPACE:-$LAB_BUCKET_NAME}] $*"; }

if [[ "$STEP" == all || "$STEP" == ingest ]]; then
  log "1/4 extraction du jeu Berka (commit epingle, sha256 verifie)"
  python3 src/ingestion/extract_berka.py --out data/bronze
  log "2/4 depot en couche bronze : $LAKE_ROOT/bronze/"
  bash src/ingestion/upload_bronze.sh data/bronze
fi

if [[ "$STEP" == all || "$STEP" == dbt ]]; then
  log "3/4 dbt build (modeles silver/gold + tests)"
  mkdir -p logs && "${DBT[@]}" build "${DBT_DIRS[@]}" 2>&1 | tee logs/dbt_build_$(date -u +%Y%m%dT%H%M%SZ).log
  aws s3 --profile default ls "$LAKE_ROOT/" --recursive --human-readable
fi

if [[ "$STEP" == all || "$STEP" == verify ]]; then
  log "4/4 verification independante (Python stdlib, depuis les objets S3)"
  rm -rf data/check && mkdir -p data/check/bronze data/check/silver data/check/gold
  aws s3 --profile default cp --recursive "$LAKE_ROOT/bronze/" data/check/bronze/
  aws s3 --profile default cp --recursive "$LAKE_ROOT/silver/" data/check/silver/
  aws s3 --profile default cp --recursive "$LAKE_ROOT/gold/" data/check/gold/ \
    --exclude '*' --include '*.csv'
  python3 src/verification/verify_results.py --bronze data/check/bronze --gold data/check/gold
  if aws s3 --profile default ls "$LAKE_ROOT/silver/hop/" >/dev/null 2>&1; then
    log "comparaison silver Hop / silver dbt"
    duckdb -c "SET VARIABLE lake = '$LAKE_ROOT';" -f src/verification/compare_hop_dbt.sql
  fi
fi
