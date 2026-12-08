# Preuves d'exécution

Chaque capture montre le namespace Onyxia (`user-…-ece`) et la date et l'heure. Dans le terminal, on les affiche avant chaque commande avec :
`stamp(){ echo "[$(TZ=Europe/Paris date '+%F %T %Z')] namespace=$KUBERNETES_NAMESPACE"; }` puis `stamp`.

Les captures 01 à 07 viennent du namespace d'Arthur (`user-a-reynaud-ece`), les captures 08 à 14 de celui de Léo (`user-l-vazsampaio--destot-ece`) : chacun a fait tourner le pipeline dans son propre bucket.

| Fichier | Ce qu'on y voit | Commande ou écran |
|---|---|---|
| `01_onyxia_service.jpg` | Service `vscode-pyspark` déployé et pod `Running` dans le namespace | `helm list`, `kubectl get pods` |
| `02_s3_bronze.jpg` | Extraction (3,40 Mo) et contenu de `bronze/` | `bash src/run_pipeline.sh ingest` |
| `03_s3_metadata.jpg` | Métadonnées `source`, `commit` et `sha256` de `trans.asc` | `aws s3api head-object --bucket $KUBERNETES_NAMESPACE --key gr05/rapprochement/bronze/trans.asc` |
| `04_dbt_build.jpg` | `dbt build` : 48 PASS, `Completed successfully` | `bash src/run_pipeline.sh dbt` |
| `05_s3_silver_gold.jpg` | Contenu de `silver/` et de `gold/` | `aws s3 ls s3://$KUBERNETES_NAMESPACE/gr05/rapprochement/ --recursive --human-readable` |
| `06_verification.jpg` | `VERIFICATION REUSSIE`, tous les indicateurs OK | `bash src/run_pipeline.sh verify` |
| `07_duckdb_gold.jpg` | Lecture directe de `kpi_summary.csv` sur S3 | DuckDB `from read_csv('s3://…/gold/kpi_summary.csv')` |
| `08_k8s_job_ingest.jpg` | Job d'ingestion `Complete` et ses logs | `kubectl apply -f k8s/job-ingest-bronze.yaml`, `kubectl logs job/rappro-ingest-bronze -c upload` |
| `09_k8s_job_dbt.jpg` | Job dbt `Complete`, logs dbt : 46 PASS (commit 908a95d) ; sur le code final, voir `historique/arthur/c18_11_job_dbt_logs_pass48.jpg` (48 PASS) | `kubectl logs job/rappro-dbt-build -c dbt` |
| `10_benchmarks.jpg` | DuckDB, pandas et Spark : 34 962 paires chacun ; CSV contre Parquet | `uv run python src/benchmarks/bench_alternatives.py --bronze data/bronze --silver data/check/silver` |
| `11_hop_pipeline.jpg` | Pipeline Hop exécuté, 34 962 lignes écrites | Hop Web › onglet *Metrics* |
| `12_hop_vs_dbt.jpg` | Comparaison Hop / dbt : 0 ligne d'écart dans les deux sens | `bash src/run_pipeline.sh verify` |
| `13_data_quality.jpg` | Problèmes de qualité relus depuis S3 | DuckDB `from read_csv('s3://…/gold/data_quality_issues.csv')` |
| `14_github_commits.jpg` | Commits des deux membres | GitHub › Insights › Contributors |

L'onglet *Metrics* de Hop Web n'affiche ni namespace ni heure : la capture 11 est complétée par `historique/leo/c15_06_s3_silver_hop_34962.jpg`, qui relit les 34 962 lignes sur S3 avec la ligne `stamp`.

## Historique

Les captures 01 à 14 ci-dessus ont été refaites sur le code final (6-8 décembre). `historique/arthur/` et `historique/leo/` gardent, elles, les captures prises au moment de chaque commit, du 26 novembre au 7 décembre, dans le namespace de chacun. Le préfixe donne le numéro du commit (`c09_03_...` : commit 9, troisième capture) ; la date affichée sur la capture correspond à celle du commit dans `git log`. Elles montrent que chaque étape a été exécutée et vérifiée au fil du projet, pas seulement à la fin.
