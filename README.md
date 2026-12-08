# Rapprochement bancaire automatique · Gr05

**Auteurs** : REYNAUD Arthur, VAZ-SAMPAIO-DESTOT Léo

**Prérequis** : un service `vscode-pyspark` lancé sur Onyxia, qui fournit déjà AWS CLI, DuckDB et `kubectl`. Les dépendances Python (dont `dbt-duckdb`) s'installent avec `uv sync`. Pour l'accès au stockage, on colle dans le terminal le script « AWS CLI » de la page S3 d'Onyxia, puis on crée le secret DuckDB `s3_onyxia_connection` comme dans le lab DuckDB. Les clés expirent au bout de quelques heures : il faut alors recoller le script.

**Dataset** : on a choisi le *Berka Financial Dataset*, publié pour le PKDD'99 Discovery Challenge. Ce sont de vraies données de clients d'une banque tchèque entre 1993 et 1998, anonymisées.
- On le récupère sur <https://github.com/jlacko/berka-dataset>, figé au commit `77e9972`, et le script d'extraction contrôle l'empreinte sha256 de chaque fichier. Le jeu est décrit sur <https://relational.fel.cvut.cz/dataset/Financial>.
- Il n'a pas de licence explicite : les organisateurs du PKDD'99 l'ont diffusé pour la recherche et l'enseignement. Téléchargé le 25/11/2026.
- Le relevé complet (`trans.asc`) fait 69,4 Mo, trop pour le sujet. On garde seulement les 34 962 virements émis de juillet à décembre 1998, sans toucher aux lignes. Avec les ordres permanents (6 471), les comptes (4 500) et les prêts (682), le brut fait **3,40 Mo** (détail dans `manifest.json`).

**Problématique** : chaque ordre permanent devrait produire un virement par mois. On veut savoir combien de ces virements attendus on retrouve automatiquement dans le relevé, sans jamais rattacher un virement à deux paiements, et isoler ceux qui manquent pour que la comptabilité les vérifie.

**Chemins S3** : tout est dans le bucket `$KUBERNETES_NAMESPACE` (`user-<identifiant Onyxia>`), sous `gr05/rapprochement/`.
- `bronze/` : les fichiers `.asc` bruts et `manifest.json`
- `silver/` : les tables nettoyées `stg_*.parquet`
- `gold/` : les résultats (`expected_payments`, `matches`, `reconciliation`, `unexpected_transfers`, `order_status`, `strategy_comparison` en `.parquet`) et les fichiers à lire directement (`kpi_summary.csv`, `exceptions_for_review.csv`, `data_quality_issues.csv`)
- `silver/hop/` et `quarantine/` : sorties du pipeline Hop

**Reproduction** : depuis le terminal du service Onyxia, une fois les prérequis en place.
```bash
git clone https://github.com/arthur-ryd05/bigdata_project && cd bigdata_project
uv sync
bash src/run_pipeline.sh
```
Le script enchaîne les quatre étapes : extraction du jeu Berka, dépôt du brut en bronze sur S3, `dbt build` (silver, gold et tous les tests), puis la vérification indépendante.
- **Reprendre une étape.** Chaque étape se relance seule sans rien casser : `bash src/run_pipeline.sh ingest`, `dbt` ou `verify`. Pour travailler dans dbt directement, on exporte d'abord `LAKE_ROOT=s3://$KUBERNETES_NAMESPACE/gr05/rapprochement`, puis on lance par exemple `uv run dbt build --select reconciliation+` ou `uv run dbt retry` depuis `src/rapprochement/`. Le test unitaire de la cascade se lance avec `uv run dbt test --select test_type:unit`.
- **Si S3 refuse l'accès** (`InvalidAccessKeyId`, `ExpiredToken` ou `403`), les clés ont expiré : on recolle le script « AWS CLI » d'Onyxia et on recrée le secret DuckDB.
- **Dans le cluster.** On crée la configuration avec `bash k8s/create-config.sh`, puis on lance `kubectl apply -f k8s/job-ingest-bronze.yaml` (logs : `kubectl logs job/rappro-ingest-bronze -c upload`) et `kubectl apply -f k8s/job-dbt-build.yaml` (logs : `kubectl logs job/rappro-dbt-build -c dbt`). Le Job dbt clone le dépôt à la révision `GIT_REF`. Avant de relancer un Job, on supprime l'ancien avec `kubectl delete job <nom>`.
- **Hop.** Une deuxième chaîne bronze → silver du relevé tourne dans Apache Hop (`src/hop/`, mode d'emploi dans `src/hop/README.md`). `bash src/run_pipeline.sh verify` la compare à dbt dès que `silver/hop/` existe : on attend 0 ligne d'écart.
- **Vérification.** `src/verification/verify_results.py` refait l'appariement exact en Python pur, sans DuckDB, à partir des fichiers bruts, et compare ses chiffres au gold. Il s'arrête en erreur au moindre écart.
- **Mesures.** Après un `verify`, `uv run python src/benchmarks/bench_alternatives.py --bronze data/bronze --silver data/check/silver` compare DuckDB, pandas et Spark, puis la lecture du CSV et du Parquet.
- **Preuves et rapport.** Les 14 captures numérotées de `evidence/` (détail dans `evidence/README.md`) ont été refaites sur le code final, du 6 au 8 décembre, avec le namespace Onyxia et l'heure. `evidence/historique/` garde les captures prises au fil des commits, du 26 novembre au 7 décembre : le préfixe `cNN` donne le numéro du commit, donc la date se lit sur la capture et sur l'historique Git. Le rapport (4 pages) est dans `report/`.
