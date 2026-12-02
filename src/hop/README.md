# Pipeline Hop : bronze → silver du relevé

`pipelines/silver-transfers.hpl` est une deuxième implémentation, indépendante de dbt, du passage bronze → silver du relevé. Le résultat est comparé à `stg_transfers` par `src/verification/compare_hop_dbt.sql`.

`Text file input` (`;`, `"`, CRLF) → `String operations` (trim, banque en majuscules, compte complété à 8 chiffres) → `Filter rows` (`type = VYDAJ` et `operation = PREVOD NA UCET`) → `Select values` (types) → `Parquet file output` (`silver/hop/transfers`). Les lignes rejetées par le filtre partent dans `Text file output`, qui écrit `quarantine/transfers`.

## Exécution sur Onyxia (labs 11.hop 2-1 et 2-2)

1. Déployer Hop Web avec le lab `lab-2-1-deployment` : ConfigMap `server.xml`, Secret `hop-s3` et `kubectl apply -f lab_hop/hop-web.yaml`.
2. Dans Hop Web, enregistrer le projet `hop-project` avec l'environnement `hop-project-development`. Dans `hop-project-env.json`, définir `LAB_BUCKET_NAME=$KUBERNETES_NAMESPACE` et `AWS_S3_ENDPOINT=s3.seaweedfs.adm.adaltas.cloud`.
3. Créer la *S3 Connection* `Onyxia` : région `us-east-1`, authentification `Default`, endpoint `https://${AWS_S3_ENDPOINT}`, *path-style* coché.
4. Copier le pipeline dans le pod :
   ```bash
   POD=$(kubectl get pod -l app.kubernetes.io/name=hop-web -o jsonpath='{.items[0].metadata.name}')
   kubectl exec "$POD" -- mkdir -p /home/hop/hop-project/pipelines
   kubectl cp src/hop/pipelines/silver-transfers.hpl "$POD":/home/hop/hop-project/pipelines/
   ```
5. Ouvrir `silver-transfers.hpl` et vérifier la prévisualisation de `Text file input` : 34 962 lignes, 10 champs. Lancer ensuite le pipeline (▶, run configuration `local`). Le paramètre `DATA_ROOT` vaut par défaut `onyxia://${LAB_BUCKET_NAME}/gr05/rapprochement`.
6. Comparer avec dbt (0 ligne d'écart attendue dans les deux sens) :
   ```bash
   duckdb -c "SET VARIABLE lake = 's3://$KUBERNETES_NAMESPACE/gr05/rapprochement';" -f src/verification/compare_hop_dbt.sql
   ```
7. Rapatrier le projet Hop (métadonnées comprises) dans le dépôt : `kubectl cp "$POD":/home/hop/hop-project src/hop/hop-project`.
