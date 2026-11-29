"""Verification independante des resultats gold (passe d'appariement exacte).

Recalcule les indicateurs a partir des fichiers BRUTS (bronze) avec la seule
bibliotheque standard Python : autre moteur (pas de DuckDB), autre code
(tables de hachage en memoire au lieu de jointures SQL), autre lecture des
fichiers (octets bruts). Compare ensuite au kpi_summary.csv et a la liste
exceptions_for_review.csv produits par dbt.

    aws s3 cp --recursive s3://$BUCKET/gr05/rapprochement/bronze/ data/bronze/
    aws s3 cp --recursive s3://$BUCKET/gr05/rapprochement/gold/ data/gold/ --exclude '*' --include '*.csv'
    python3 src/verification/verify_results.py --bronze data/bronze --gold data/gold

Code de sortie 0 si tout concorde, 1 sinon.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import pathlib
import sys
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal

MONTHS = [date(1998, m, 1) for m in range(7, 13)]


def read_asc(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="ascii") as f:
        return list(csv.DictReader(f, delimiter=";", quotechar='"'))


def yymmdd(value: str) -> date:
    return date(1900 + int(value[:2]), int(value[2:4]), int(value[4:6]))


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def recompute(bronze: pathlib.Path) -> tuple[dict[str, float], set[str]]:
    orders = read_asc(bronze / "order.asc")
    trans = [t for t in read_asc(bronze / "trans.asc")
             if t["type"] == "VYDAJ" and t["operation"] == "PREVOD NA UCET"]
    loans = {int(l["account_id"]): add_months(yymmdd(l["date"]), int(l["duration"]))
             for l in read_asc(bronze / "loan.asc")}

    # index du releve par cle complete (comparaison numerique des comptes : insensible aux zeros)
    index: dict[tuple, list[str]] = defaultdict(list)
    for t in trans:
        d = yymmdd(t["date"])
        key = (int(t["account_id"]), t["bank"].strip(), int(t["account"]),
               Decimal(t["amount"]), date(d.year, d.month, 1))
        index[key].append(t["trans_id"])

    reasons: Counter[str] = Counter()
    used: Counter[str] = Counter()
    exceptions: set[str] = set()
    for o in orders:
        account = int(o["account_id"])
        ptype = o["k_symbol"].strip()
        for month in MONTHS:
            key = (account, o["bank_to"].strip(), int(o["account_to"]), Decimal(o["amount"]), month)
            hits = index.get(key, [])
            expected_id = f"{o['order_id']}-{month:%Y%m}"
            if len(hits) == 1:
                reasons["matched"] += 1
                used[hits[0]] += 1
                continue
            if ptype == "LEASING":
                reason = "leasing_never_in_statement"
            elif ptype == "UVER" and account not in loans:
                reason = "loan_order_without_loan_record"
            elif ptype == "UVER" and loans[account] < month:
                reason = "loan_already_repaid"
            else:
                reason = "unexplained" if not hits else "several_candidates"
            reasons[reason] += 1
            if reason != "loan_already_repaid":
                exceptions.add(expected_id)

    unexpected = [t["trans_id"] for t in trans if used[t["trans_id"]] == 0]
    exceptions.update(unexpected)
    expected_total = len(orders) * len(MONTHS)
    kpis = {
        "expected_payments": expected_total,
        "transfers_in_statement": len(trans),
        "matched_exact": reasons["matched"],
        "missing": expected_total - reasons["matched"] - reasons["several_candidates"],
        "missing_explained_loan_repaid": reasons["loan_already_repaid"],
        "unexpected_transfers": len(unexpected),
        "items_for_review": len(exceptions),
        "expected_matched_pct": round(100 * reasons["matched"] / expected_total, 2),
    }
    if any(n > 1 for n in used.values()):
        raise SystemExit("un virement est rattache a deux paiements attendus")
    return kpis, exceptions


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bronze", type=pathlib.Path, required=True)
    parser.add_argument("--gold", type=pathlib.Path, required=True)
    args = parser.parse_args()

    kpis, exceptions = recompute(args.bronze)
    with (args.gold / "kpi_summary.csv").open(newline="") as f:
        gold = {row["kpi"]: float(row["value"]) for row in csv.DictReader(f)}
    with (args.gold / "exceptions_for_review.csv").open(newline="") as f:
        gold_exceptions = {row["item_id"] for row in csv.DictReader(f)}

    ok = True
    for name, value in kpis.items():
        same = abs(gold[name] - value) < 1e-9
        ok &= same
        print(f"{'OK  ' if same else 'DIFF'} {name:32} python={value:>10} dbt={gold[name]:>10}")
    same = exceptions == gold_exceptions
    ok &= same
    print(f"{'OK  ' if same else 'DIFF'} exceptions (identifiants)        "
          f"python={len(exceptions)} dbt={len(gold_exceptions)} "
          f"ecart={len(exceptions ^ gold_exceptions)}")
    print("VERIFICATION", "REUSSIE" if ok else "ECHOUEE")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
