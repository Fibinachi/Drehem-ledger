#!/usr/bin/env python3
"""Build monthly inflow/outflow aggregates for the Drehem seasonal chart.

Reads ledger/drehem-ledger.db (transactions joined to tablets on pn for the
month), writes webapp/data/seasonal.js and webapp/monthly-aggregates.csv.

Month numbers follow the Reichskalender order used in scripts/provincial_build2.py
MONTH_NUM (1 masz-da-gu7 ... 12 sze-sag11-ku5, 13 diri intercalary).
Month 0 or NULL on a tablet means no month recorded: those transactions are
excluded from the monthly chart and reported separately.

Ground truth to reconcile against:
  overall receipts qty 329,036; disbursements 574,891
  Amar-Suen year 5: receipts 25,418; disbursements 54,351; transfers 4,264
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "ledger" / "drehem-ledger.db"
OUT_JS = ROOT / "webapp" / "data" / "seasonal.js"
OUT_CSV = ROOT / "webapp" / "monthly-aggregates.csv"

MONTH_NAMES = {
    1: "maš-da-gu7",
    2: "gu4-si-su",
    3: "sig4-ga",
    4: "šu-numun",
    5: "izi-izi-gar",
    6: "kin-inanna",
    7: "du6-ku3",
    8: "apin-du8-a",
    9: "gan-gan-e3",
    10: "ab-e3",
    11: "ziz-a",
    12: "še-sag11-ku5",
}

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

# Overall monthly aggregates, months 1-12
rows = con.execute("""
    SELECT t.month, tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12
    GROUP BY t.month, tr.txn_type
""").fetchall()

monthly = {m: {"receipt": [0, 0], "disbursement": [0, 0], "transfer": [0, 0]}
           for m in range(1, 13)}
for month, typ, n, qty in rows:
    monthly[month][typ] = [n, qty]

# Excluded from the monthly chart: no month recorded (NULL or 0), split by
# whether the tablet still carries a year, plus orphan transactions whose
# tablet row is missing entirely.
excluded = {}
for cat, typ, n, qty in con.execute("""
    SELECT 'year_no_month', tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE (t.month IS NULL OR t.month = 0) AND t.year IS NOT NULL
    GROUP BY tr.txn_type
    UNION ALL
    SELECT 'no_date_at_all', tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.year IS NULL
    GROUP BY tr.txn_type
    UNION ALL
    SELECT 'no_tablet_row', tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr LEFT JOIN tablets t ON tr.pn = t.pn
    WHERE t.pn IS NULL
    GROUP BY tr.txn_type
"""):
    excluded.setdefault(cat, {})[typ] = [n, qty]

excluded_tot = {typ: [sum(excluded[c].get(typ, [0, 0])[0] for c in excluded),
                      sum(excluded[c].get(typ, [0, 0])[1] for c in excluded)]
                for typ in ("receipt", "disbursement", "transfer")}

# Per king-year monthly aggregates
by_year = {}
for king, year, month, typ, n, qty in con.execute("""
    SELECT t.king, t.year, t.month, tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12
    GROUP BY t.king, t.year, t.month, tr.txn_type
    ORDER BY t.king, t.year, t.month
"""):
    key = f"{king} {year}"
    by_year.setdefault(key, {m: {"receipt": [0, 0], "disbursement": [0, 0],
                                 "transfer": [0, 0]} for m in range(1, 13)})
    by_year[key][month][typ] = [n, qty]

# King-year roster (tablet counts)
years = [{"king": k, "year": y, "tablets": n} for k, y, n in con.execute("""
    SELECT king, year, COUNT(*) FROM tablets
    WHERE king IS NOT NULL AND year IS NOT NULL
    GROUP BY king, year ORDER BY king, year
""")]

# Grain and flour receipts are recorded in sila, not head of livestock, so
# they are plotted separately from the livestock bars. The existing webapp
# already excludes them from the livestock balance (README: 12 receipts,
# 32,160 sila, on 5 manually parsed tablets).
GRAIN = ("barley", "eša-flour", "sprinkling-flour")
grain_by_month = {m: [0, 0] for m in range(1, 13)}
grain_excluded = [0, 0]
for month, n, qty in con.execute("""
    SELECT t.month, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE tr.commodity IN ('barley','eša-flour','sprinkling-flour')
    GROUP BY t.month
"""):
    if month is not None and 1 <= month <= 12:
        grain_by_month[month] = [n, qty]
    else:
        grain_excluded = [n, qty]
grain_total = con.execute("""
    SELECT COUNT(*), SUM(qty) FROM transactions
    WHERE commodity IN ('barley','eša-flour','sprinkling-flour')
""").fetchone()

# Livestock-only monthly aggregates: the chart bars.
monthly_livestock = {m: {"receipt": [monthly[m]["receipt"][0] - grain_by_month[m][0],
                                     monthly[m]["receipt"][1] - grain_by_month[m][1]],
                         "disbursement": monthly[m]["disbursement"],
                         "transfer": monthly[m]["transfer"]}
                     for m in range(1, 13)}
# Livestock-only per king-year monthly aggregates.
by_year_livestock = {}
for key, months in by_year.items():
    by_year_livestock[key] = {}
    for m in range(1, 13):
        by_year_livestock[key][m] = {
            "receipt": months[m]["receipt"],
            "disbursement": months[m]["disbursement"],
            "transfer": months[m]["transfer"],
        }
for king, year, month, n, qty in con.execute("""
    SELECT t.king, t.year, t.month, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE tr.commodity IN ('barley','eša-flour','sprinkling-flour')
      AND t.month BETWEEN 1 AND 12
    GROUP BY t.king, t.year, t.month
"""):
    key = f"{king} {year}"
    if key in by_year_livestock:
        v = by_year_livestock[key][month]["receipt"]
        by_year_livestock[key][month]["receipt"] = [v[0] - n, v[1] - qty]
# Grain by king-year-month, for the CSV.
grain_by_year = {}
for king, year, month, n, qty in con.execute("""
    SELECT t.king, t.year, t.month, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE tr.commodity IN ('barley','eša-flour','sprinkling-flour')
      AND t.month BETWEEN 1 AND 12
    GROUP BY t.king, t.year, t.month
"""):
    grain_by_year[(f"{king} {year}", month)] = [n, qty]

# Per king-year totals (ALL transactions for tablets of that king-year,
# dated or not) so the page can show coverage of each single-year view.
year_totals = {}
for king, year, typ, n, qty in con.execute("""
    SELECT t.king, t.year, tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.king IS NOT NULL AND t.year IS NOT NULL
    GROUP BY t.king, t.year, tr.txn_type
"""):
    key = f"{king} {year}"
    year_totals.setdefault(key, {})[typ] = [n, qty]

# The year selector offers the four reigns only. Tablets dated to year 00,
# the '--' placeholder, and the single Amar-Suena tablet are included in
# the All years view but are not offered as single years.
SELECTOR_KINGS = ("Šulgi", "Amar-Suen", "Šū-Suen", "Ibbi-Suen")
selector_years = [y for y in years
                  if y["king"] in SELECTOR_KINGS and y["year"] > 0]
selector_years.sort(key=lambda y: (SELECTOR_KINGS.index(y["king"]), y["year"]))

# Day coverage (for the caveats note)
day_cov = con.execute("""
    SELECT COUNT(*) FROM tablets WHERE month BETWEEN 1 AND 12 AND day IS NOT NULL
""").fetchone()[0]
dated_tablets = con.execute("""
    SELECT COUNT(*) FROM tablets WHERE month BETWEEN 1 AND 12
""").fetchone()[0]

# ---- reconciliation ----
def total(monthly_dict, typ):
    return sum(v[typ][1] for v in monthly_dict.values())

overall = {typ: con.execute(
    "SELECT COUNT(*), SUM(qty) FROM transactions WHERE txn_type=?", (typ,)
).fetchone() for typ in ("receipt", "disbursement", "transfer")}

errors = []
for typ, (n, qty) in overall.items():
    recon = total(monthly, typ) + excluded_tot[typ][1]
    if recon != qty:
        errors.append(f"{typ}: monthly+excluded={recon} != overall={qty}")
# Amar-Suen 5 ground truth covers ALL its transactions, so the monthly
# slice plus its undated-month transactions must equal it.
as5 = by_year.get("Amar-Suen 5", {})
as5_undated = con.execute("""
    SELECT tr.txn_type, SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.king = 'Amar-Suen' AND t.year = 5 AND (t.month IS NULL OR t.month = 0)
    GROUP BY tr.txn_type
""").fetchall()
as5_und = dict(as5_undated)
as5_r = sum(v["receipt"][1] for v in as5.values()) + as5_und.get("receipt", 0)
as5_d = sum(v["disbursement"][1] for v in as5.values()) + as5_und.get("disbursement", 0)
as5_t = sum(v["transfer"][1] for v in as5.values()) + as5_und.get("transfer", 0)
if (as5_r, as5_d, as5_t) != (25418, 54351, 4264):
    errors.append(f"Amar-Suen 5: R={as5_r} D={as5_d} T={as5_t} != 25418/54351/4264")
# Livestock-only reconciliation: bars exclude grain (sila), so they sum to
# the livestock receipt total, and livestock + grain = ledger receipt total.
livestock_receipt_qty = overall["receipt"][1] - grain_total[1]
livestock_monthly = total(monthly_livestock, "receipt")
# grain in the excluded set: grain with no month = grain_excluded qty
grain_excluded_qty = grain_excluded[1]
livestock_excluded = excluded_tot["receipt"][1] - grain_excluded_qty
if livestock_monthly + livestock_excluded != livestock_receipt_qty:
    errors.append(f"livestock receipts: monthly={livestock_monthly} + excluded={livestock_excluded} != {livestock_receipt_qty}")
if livestock_receipt_qty + grain_total[1] != overall["receipt"][1]:
    errors.append("livestock + grain != ledger receipt total")
if grain_total != (12, 32160):
    errors.append(f"grain total {grain_total} != (12, 32160)")

print("RECONCILIATION")
print(f"  overall receipts     qty={overall['receipt'][1]}  monthly={total(monthly,'receipt')}  excluded={excluded_tot['receipt'][1]}")
print(f"  overall disbursements qty={overall['disbursement'][1]}  monthly={total(monthly,'disbursement')}  excluded={excluded_tot['disbursement'][1]}")
print(f"  overall transfers    qty={overall['transfer'][1]}  monthly={total(monthly,'transfer')}  excluded={excluded_tot['transfer'][1]}")
print(f"  Amar-Suen 5: R={as5_r} D={as5_d} T={as5_t} (expect 25418/54351/4264)")
print(f"  livestock receipts: monthly={livestock_monthly} + excluded={livestock_excluded} = {livestock_monthly + livestock_excluded} (expect {livestock_receipt_qty} head)")
print(f"  grain receipts: {grain_total[0]} txns, {grain_total[1]} sila; livestock + grain = {livestock_receipt_qty + grain_total[1]} (expect 329036)")
print(f"  excluded detail: {json.dumps(excluded)}")
print(f"  dated tablets with a day: {day_cov} of {dated_tablets}")
print(f"  king-years in roster: {len(years)}")
if errors:
    print("MISMATCH:")
    for e in errors:
        print("  " + e)
    sys.exit(1)
print("  OK: all totals reconcile.")

data = {
    "month_names": {str(m): MONTH_NAMES[m] for m in range(1, 13)},
    "monthly_all_years": monthly,
    "monthly_by_year": by_year,
    "monthly_livestock": monthly_livestock,
    "monthly_by_year_livestock": by_year_livestock,
    "grain_by_month": grain_by_month,
    "grain_excluded_no_month": grain_excluded,
    "grain_total": {"n": grain_total[0], "qty": grain_total[1]},
    "livestock_receipt_qty": livestock_receipt_qty,
    "years": years,
    "selector_years": selector_years,
    "year_totals": year_totals,
    "excluded_no_month": excluded,
    "excluded_totals": excluded_tot,
    "totals": {typ: {"n": overall[typ][0], "qty": overall[typ][1]}
               for typ in overall},
    "notes": {
        "month_source": "tablets.month, Reichskalender order per scripts/provincial_build2.py MONTH_NUM",
        "excluded": "transactions whose tablet has month NULL or 0 (no month recorded)",
        "transfers": "transfers are internal moves, excluded from the inflow/outflow bars",
    },
}

OUT_JS.write_text("window.SEASONAL = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n")

with open(OUT_CSV, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["scope", "king", "year", "month", "month_name",
                "receipts_n", "receipts_qty", "disbursements_n", "disbursements_qty",
                "transfers_n", "transfers_qty",
                "grain_receipts_n", "grain_receipts_qty",
                "livestock_receipts_n", "livestock_receipts_qty"])
    for m in range(1, 13):
        v = monthly[m]
        lv = monthly_livestock[m]
        w.writerow(["all_years", "", "", m, MONTH_NAMES[m],
                    v["receipt"][0], v["receipt"][1],
                    v["disbursement"][0], v["disbursement"][1],
                    v["transfer"][0], v["transfer"][1],
                    grain_by_month[m][0], grain_by_month[m][1],
                    lv["receipt"][0], lv["receipt"][1]])
    for key in sorted(by_year):
        king, year = key.rsplit(" ", 1)
        for m in range(1, 13):
            v = by_year[key][m]
            lv = by_year_livestock[key][m]
            g = grain_by_year.get((key, m), [0, 0])
            w.writerow(["single_year", king, year, m, MONTH_NAMES[m],
                        v["receipt"][0], v["receipt"][1],
                        v["disbursement"][0], v["disbursement"][1],
                        v["transfer"][0], v["transfer"][1],
                        g[0], g[1],
                        lv["receipt"][0], lv["receipt"][1]])
    grain_excl = {}
    for cat, n, qty in con.execute("""
        SELECT 'year_no_month', COUNT(*), SUM(tr.qty)
        FROM transactions tr JOIN tablets t ON tr.pn = t.pn
        WHERE tr.commodity IN ('barley','eša-flour','sprinkling-flour')
          AND (t.month IS NULL OR t.month = 0) AND t.year IS NOT NULL
        UNION ALL
        SELECT 'no_date_at_all', COUNT(*), SUM(tr.qty)
        FROM transactions tr JOIN tablets t ON tr.pn = t.pn
        WHERE tr.commodity IN ('barley','eša-flour','sprinkling-flour')
          AND t.year IS NULL
    """):
        grain_excl[cat] = [n, qty or 0]
    for cat in ("year_no_month", "no_date_at_all", "no_tablet_row"):
        for typ in ("receipt", "disbursement", "transfer"):
            n, qty = excluded.get(cat, {}).get(typ, [0, 0])
            row = ["excluded_" + cat, "", "", "", "", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
            col = {"receipt": (5, 6), "disbursement": (7, 8), "transfer": (9, 10)}[typ]
            row[col[0]] = n
            row[col[1]] = qty
            if typ == "receipt":
                gn, gq = grain_excl.get(cat, [0, 0])
                row[11] = gn
                row[12] = gq
                row[13] = n - gn
                row[14] = qty - gq
            w.writerow(row)

print(f"wrote {OUT_JS}")
print(f"wrote {OUT_CSV}")
