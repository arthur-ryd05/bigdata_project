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

**Reproduction** : les commandes complètes arrivent avec l'orchestration. Pour l'instant, la vérification indépendante se lance ainsi, après avoir copié `bronze/` et `gold/` en local :
```bash
python3 src/verification/verify_results.py --bronze data/check/bronze --gold data/check/gold
```
Elle recalcule l'appariement exact en Python pur, sans DuckDB, et s'arrête avec une erreur si un chiffre ne correspond pas.
