"""Mesures qui justifient les choix techniques (a lancer sur Onyxia).

1. Moteur : appariement exact (cle complete + mois) avec DuckDB, pandas et Spark.
2. Format : lecture du releve en CSV brut vs Parquet silver (taille, temps).

    uv run python src/benchmarks/bench_alternatives.py \
        --bronze data/bronze --silver data/check/silver --repeat 5

A lancer avec uv run (duckdb et pandas sont dans les dependances du projet ; pyspark
est fourni par le service vscode-pyspark). Lancer d abord `bash src/run_pipeline.sh verify`
pour disposer de data/check/silver.
Requete mesuree : jointure sur la cle complete, sans le mois ni la regle 1-1. Chaque ordre
etant execute au plus une fois par mois, elle donne le meme nombre de paires que la passe
exacte du pipeline (34 962) : ce nombre sert de controle de coherence entre moteurs.

Les moteurs absents de l'environnement sont signales et ignores.
Resultats imprimes et ecrits dans logs/bench_<date>.csv.
"""

from __future__ import annotations

import argparse
import csv
import os
import pathlib
import platform
import statistics
import time
from datetime import datetime, timezone

MATCH_SQL = """
with o as (
  select account_id, bank_to, cast(account_to as bigint) account_to, cast(amount as decimal(12,2)) amount
  from read_csv('{bronze}/order.asc', delim=';', quote='"', header=true, all_varchar=true)
), t as (
  select account_id, bank, cast(account as bigint) account, cast(amount as decimal(12,2)) amount
  from read_csv('{bronze}/trans.asc', delim=';', quote='"', header=true, all_varchar=true)
)
select count(*) from o join t
  on o.account_id = t.account_id and o.bank_to = t.bank
 and o.account_to = t.account and o.amount = t.amount
"""


def timed(fn, repeat: int) -> tuple[float, object]:
    runs, result = [], None
    for _ in range(repeat):
        start = time.perf_counter()
        result = fn()
        runs.append(time.perf_counter() - start)
    return statistics.median(runs), result


def bench_duckdb(bronze: str):
    import duckdb
    return lambda: duckdb.sql(MATCH_SQL.format(bronze=bronze)).fetchone()[0]


def bench_pandas(bronze: str):
    import pandas as pd

    def run():
        kw = dict(sep=";", quotechar='"', dtype=str, keep_default_na=False)
        o = pd.read_csv(f"{bronze}/order.asc", **kw)
        t = pd.read_csv(f"{bronze}/trans.asc", **kw)
        for df, acc in ((o, "account_to"), (t, "account")):
            df[acc] = df[acc].astype("int64")
            df["amount"] = df["amount"].astype(float).round(2)
        m = o.merge(t, left_on=["account_id", "bank_to", "account_to", "amount"],
                    right_on=["account_id", "bank", "account", "amount"])
        return len(m)
    return run


def bench_spark(bronze: str):
    from pyspark.sql import SparkSession
    spark = (SparkSession.builder.master("local[*]").appName("bench-rappro")
             .config("spark.ui.enabled", "false").getOrCreate())

    def run():
        opts = dict(sep=";", header=True, quote='"')
        spark.read.csv(f"{bronze}/order.asc", **opts).createOrReplaceTempView("o_raw")
        spark.read.csv(f"{bronze}/trans.asc", **opts).createOrReplaceTempView("t_raw")
        return spark.sql("""
            select count(*) from o_raw o join t_raw t
              on o.account_id = t.account_id and o.bank_to = t.bank
             and cast(o.account_to as bigint) = cast(t.account as bigint)
             and cast(o.amount as decimal(12,2)) = cast(t.amount as decimal(12,2))
        """).collect()[0][0]
    return run


def bench_formats(bronze: str, silver: str, repeat: int) -> list[dict]:
    import duckdb
    rows = []
    for label, src in (
        ("csv_bronze", f"read_csv('{bronze}/trans.asc', delim=';', header=true, all_varchar=true)"),
        ("parquet_silver", f"read_parquet('{silver}/stg_transfers.parquet')"),
    ):
        path = f"{bronze}/trans.asc" if label == "csv_bronze" else f"{silver}/stg_transfers.parquet"
        query = f"select account_id, sum(cast(amount as double)) from {src} group by 1"
        seconds, _ = timed(lambda: duckdb.sql(query).fetchall(), repeat)
        rows.append({"test": "format", "variant": label, "median_s": round(seconds, 4),
                     "bytes": os.path.getsize(path), "result": ""})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bronze", required=True)
    parser.add_argument("--silver", default=None)
    parser.add_argument("--repeat", type=int, default=5)
    args = parser.parse_args()

    results = []
    for name, factory in (("duckdb", bench_duckdb), ("pandas", bench_pandas), ("spark", bench_spark)):
        try:
            start = time.perf_counter()
            fn = factory(args.bronze)
            setup = time.perf_counter() - start
        except ImportError as exc:
            print(f"{name:8} absent ({exc.name}), ignore")
            continue
        seconds, matched = timed(fn, args.repeat)
        results.append({"test": "engine", "variant": name, "median_s": round(seconds, 4),
                        "bytes": "", "result": f"matched={matched} setup_s={setup:.2f}"})
    if args.silver:
        try:
            results += bench_formats(args.bronze, args.silver, args.repeat)
        except ImportError:
            print("duckdb absent : test des formats ignore")

    if not results:
        raise SystemExit("aucun moteur disponible")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    print(f"# {stamp} namespace={os.environ.get('KUBERNETES_NAMESPACE', '?')} "
          f"host={platform.node()} cpus={os.cpu_count()}")
    for r in results:
        print(f"{r['test']:7} {r['variant']:15} median={r['median_s']:>8}s {r['bytes']!s:>9} {r['result']}")
    pathlib.Path("logs").mkdir(exist_ok=True)
    with open(f"logs/bench_{stamp}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
