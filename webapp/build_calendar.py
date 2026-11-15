#!/usr/bin/env python3
"""Build the calendar and charting data for the Drehem reporting page.

Reads ledger/drehem-ledger.db (transactions joined to tablets on pn for the
date), writes webapp/data/calendar.js, per-year day-register files under
webapp/data/register/, and transparency CSVs (daily-aggregates.csv,
monthly-groups.csv, inventory.csv).

Month numbers follow the Reichskalender order used in scripts/provincial_build2.py
MONTH_NUM (1 masz-da-gu7 ... 12 sze-sag11-ku5). Day 0 or NULL on a tablet
means no day recorded; days 32 and 34 on two tablets are treated as no valid
day. Only days 1-30 are charted.

Commodity groups (bars plot livestock head only; grain is sila, listed
separately and never plotted):
  sheep  = udu, u8, sila4
  goats  = masz2, masz-da3, kir11, ud5
  cattle = gu4, ab2, amar, gukkal
  other  = lulim, szeg9-bar, uz, dara4
  grain  = barley, esa-flour, sprinkling-flour

Ground truth to reconcile against:
  overall receipts 329,036; disbursements 574,891; transfers 41,734; 59,586 txns
  Amar-Suen year 5: receipts 25,418; disbursements 54,351; transfers 4,264
  grain receipts: 12 transactions, 32,160 sila
  monthly-aggregates.csv (built by webapp/build_seasonal.py): daily sums plus
  no-day sums must equal its monthly totals for every scope and month.
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "ledger" / "drehem-ledger.db"
OUT_JS = ROOT / "webapp" / "data" / "calendar.js"
REG_DIR = ROOT / "webapp" / "data" / "register"
OUT_DAILY_CSV = ROOT / "webapp" / "daily-aggregates.csv"
OUT_MONTHLY_CSV = ROOT / "webapp" / "monthly-groups.csv"
OUT_INV_CSV = ROOT / "webapp" / "inventory.csv"
MONTHLY_CSV = ROOT / "webapp" / "monthly-aggregates.csv"

# ATF-to-cuneiform conversion for the register original-text column.
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "webapp"))
import cuneiform as CUN
from line_extract import extract_tablet
from clause_assemble import is_date_line
VALMAP = CUN.load_value_map()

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

GROUPS = ["sheep", "goats", "cattle", "other"]
GROUP_OF = {
    "udu": "sheep", "u8": "sheep", "sila4": "sheep",
    "masz2": "goats", "masz-da3": "goats", "kir11": "goats", "ud5": "goats",
    "gu4": "cattle", "ab2": "cattle", "amar": "cattle", "gukkal": "cattle",
    "lulim": "other", "szeg9-bar": "other", "uz": "other", "dara4": "other",
}
GRAIN = ("barley", "eša-flour", "sprinkling-flour")
GROUP_LABELS = {
    "sheep": "Sheep (udu, u8, sila4)",
    "goats": "Goats (masz2, masz-da3, kir11, ud5)",
    "cattle": "Cattle (gu4, ab2, amar, gukkal)",
    "other": "Other animals (lulim, szeg9-bar, uz, dara4)",
}
GROUP_COLORS = {
    "sheep": ["#1b5e20", "#b71c1c"],
    "goats": ["#2e7d32", "#c62828"],
    "cattle": ["#66bb6a", "#ef5350"],
    "other": ["#a5d6a7", "#ef9a9a"],
}
KING_ORDER = ["Šulgi", "Amar-Suen", "Šū-Suen", "Ibbi-Suen"]
SELECTOR_KINGS = tuple(KING_ORDER)
SLUG = {"Šulgi": "Sulgi", "Amar-Suen": "Amar-Suen",
        "Šū-Suen": "Shu-Suen", "Ibbi-Suen": "Ibbi-Suen"}
TYPE_CODE = {"receipt": "r", "disbursement": "d", "transfer": "t"}

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

# All commodities in the ledger must map to a group or to grain.
unmapped = [c for (c,) in con.execute(
    "SELECT DISTINCT commodity FROM transactions")
    if c not in GROUP_OF and c not in GRAIN]
if unmapped:
    print(f"UNMAPPED COMMODITIES: {unmapped}")
    sys.exit(1)

# ---- monthly per-group aggregates (month recorded, any day) ----
# monthly[key][month][type][group] = [n, qty]; grain receipts separate.
monthly = {}
grain_monthly = {}
for king, year, month, typ, comm, n, qty in con.execute("""
    SELECT t.king, t.year, t.month, tr.txn_type, tr.commodity,
           COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12
    GROUP BY t.king, t.year, t.month, tr.txn_type, tr.commodity
"""):
    key = f"{king} {year}"
    m = monthly.setdefault(key, {mm: {"receipt": {}, "disbursement": {},
                                      "transfer": {}} for mm in range(1, 13)})
    if comm in GRAIN:
        if typ == "receipt":
            g = grain_monthly.setdefault(key, {}).setdefault(month, [0, 0])
            g[0] += n
            g[1] += qty
        continue
    grp = GROUP_OF[comm]
    d = m[month][typ].setdefault(grp, [0, 0])
    d[0] += n
    d[1] += qty

# All-years monthly aggregates (sum over scopes, including king "00", year 0,
# and the "--" placeholder rows, which the seasonal page also includes).
monthly_all = {mm: {"receipt": {}, "disbursement": {}, "transfer": {}}
               for mm in range(1, 13)}
grain_all = {}
for key, months in monthly.items():
    for mm in range(1, 13):
        for typ in ("receipt", "disbursement", "transfer"):
            for grp, (n, q) in months[mm][typ].items():
                d = monthly_all[mm][typ].setdefault(grp, [0, 0])
                d[0] += n
                d[1] += q
for key, gm in grain_monthly.items():
    for mm, (n, q) in gm.items():
        d = grain_all.setdefault(mm, [0, 0])
        d[0] += n
        d[1] += q
monthly["ALL"] = monthly_all
grain_monthly["ALL"] = grain_all

# ---- month recorded but no valid day (day NULL, 0, 32, or 34) ----
nodata = {}
for king, year, month, typ, comm, n, qty in con.execute("""
    SELECT t.king, t.year, t.month, tr.txn_type, tr.commodity,
           COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12
      AND (t.day IS NULL OR t.day = 0 OR t.day > 30)
    GROUP BY t.king, t.year, t.month, tr.txn_type, tr.commodity
"""):
    key = f"{king} {year}"
    m = nodata.setdefault(key, {mm: {"receipt": {}, "disbursement": {},
                                      "transfer": {}} for mm in range(1, 13)})
    if comm in GRAIN:
        continue
    d = m[month][typ].setdefault(GROUP_OF[comm], [0, 0])
    d[0] += n
    d[1] += qty
nodata_all = {mm: {"receipt": {}, "disbursement": {}, "transfer": {}}
              for mm in range(1, 13)}
for key, months in nodata.items():
    for mm in range(1, 13):
        for typ in ("receipt", "disbursement", "transfer"):
            for grp, (n, q) in months[mm][typ].items():
                d = nodata_all[mm][typ].setdefault(grp, [0, 0])
                d[0] += n
                d[1] += q
nodata["ALL"] = nodata_all

# ---- daily per-group aggregates (month 1-12, day 1-30) ----
daily = {}
for king, year, month, day, typ, comm, n, qty in con.execute("""
    SELECT t.king, t.year, t.month, t.day, tr.txn_type, tr.commodity,
           COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12 AND t.day BETWEEN 1 AND 30
    GROUP BY t.king, t.year, t.month, t.day, tr.txn_type, tr.commodity
"""):
    key = f"{king} {year}"
    if comm in GRAIN:
        continue
    d = daily.setdefault(key, {}).setdefault(f"{month}|{day}", {
        "receipt": {}, "disbursement": {}, "transfer": {}})
    g = d[typ].setdefault(GROUP_OF[comm], [0, 0])
    g[0] += n
    g[1] += qty

# All-years rollup of the daily aggregates.
daily_all = {}
for key, days in daily.items():
    for dk, dv in days.items():
        agg = daily_all.setdefault(dk, {"receipt": {}, "disbursement": {},
                                        "transfer": {}})
        for typ in ("receipt", "disbursement", "transfer"):
            for grp, (n, q) in dv[typ].items():
                g = agg[typ].setdefault(grp, [0, 0])
                g[0] += n
                g[1] += q
daily["ALL"] = daily_all

# ---- original ATF line text per register clause (cuneiform column) ----
# The clause assembler emits one clause per (commodity, qty) on a quantity
# line, in file order, skipping date lines. Walking the same lines in the
# same order reproduces the clause list exactly, so clause_idx (0-based,
# from build_ledger.py) indexes directly into the (line_text, comm, qty)
# list. Each register row is verified against the ATF (commodity and qty
# must match); a mismatch is a build failure, never a silent guess.
def clause_lines(text):
    """Ordered (line_text, commodity, qty) per clause, parallel to assemble()."""
    out = []
    for _no, t, e in extract_tablet(text):
        if is_date_line(t):
            continue
        if not e["qty"]:
            continue
        for comm, qty in e["qty"]:
            out.append((t, comm, qty))
    return out

reg_pns = {pn for (pn,) in con.execute("""
    SELECT DISTINCT tr.pn FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12 AND t.day BETWEEN 1 AND 30
      AND t.king IN ('Šulgi', 'Amar-Suen', 'Šū-Suen', 'Ibbi-Suen')
      AND t.year > 0
""")}
atf_text = {}
_buf, _cur = [], None
with open(ROOT / "sources" / "drehem.atf", encoding="utf-8") as _f:
    for _line in _f:
        if _line.startswith("&P"):
            if _buf and _cur in reg_pns:
                atf_text[_cur] = "".join(_buf)
            _buf, _cur = [_line], _line[1:].split()[0]
        else:
            _buf.append(_line)
    if _buf and _cur in reg_pns:
        atf_text[_cur] = "".join(_buf)
line_map = {pn: clause_lines(text) for pn, text in atf_text.items()}
orig_cun = 0
orig_atf = 0
orig_failures = []

# ---- day register rows (full date), per selector year ----
register = {}
for (txn_id, pn, clause_idx, typ, comm, qty, raw_from, raw_to,
     king, year, month, day) in con.execute("""
    SELECT tr.txn_id, tr.pn, tr.clause_idx, tr.txn_type, tr.commodity,
           tr.qty, tr.raw_from, tr.raw_to, t.king, t.year, t.month, t.day
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12 AND t.day BETWEEN 1 AND 30
      AND t.king IN ('Šulgi', 'Amar-Suen', 'Šū-Suen', 'Ibbi-Suen')
      AND t.year > 0
    ORDER BY t.king, t.year, t.month, t.day, tr.pn, tr.clause_idx
"""):
    key = f"{king} {year}"
    daykey = f"{month}|{day}"
    row = [txn_id, pn, TYPE_CODE[typ], comm, qty, raw_from, raw_to, clause_idx]
    lines = line_map.get(pn)
    if lines is None:
        orig_failures.append(f"txn {txn_id} pn {pn}: no ATF text")
        row += ["", 0]
    elif clause_idx >= len(lines):
        orig_failures.append(
            f"txn {txn_id} pn {pn} clause {clause_idx}: only {len(lines)} clauses")
        row += ["", 0]
    else:
        line_text, lcomm, lqty = lines[clause_idx]
        if (lcomm, lqty) != (comm, qty):
            orig_failures.append(
                f"txn {txn_id} pn {pn} clause {clause_idx}: "
                f"ATF ({lcomm},{lqty}) != DB ({comm},{qty})")
            row += ["", 0]
        else:
            orig_text, is_cun = CUN.convert_line(line_text, VALMAP)
            row += [orig_text, 1 if is_cun else 0]
            if is_cun:
                orig_cun += 1
            else:
                orig_atf += 1
    register.setdefault(key, {}).setdefault(daykey, []).append(row)

# ---- king-year roster and selector years ----
years = [{"king": k, "year": y, "tablets": n} for k, y, n in con.execute("""
    SELECT king, year, COUNT(*) FROM tablets
    WHERE king IS NOT NULL AND year IS NOT NULL
    GROUP BY king, year ORDER BY king, year
""")]
selector_years = [y for y in years
                  if y["king"] in SELECTOR_KINGS and y["year"] > 0]
selector_years.sort(key=lambda y: (KING_ORDER.index(y["king"]), y["year"]))
for y in selector_years:
    y["king_cun"] = CUN.KING_CUN[y["king"]]
    y["year_cun"] = CUN.render_int(y["year"])

# Per king-year totals (all transactions for tablets of that king-year,
# dated or not), for coverage display.
year_totals = {}
for king, year, typ, n, qty in con.execute("""
    SELECT t.king, t.year, tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.king IS NOT NULL AND t.year IS NOT NULL
    GROUP BY t.king, t.year, tr.txn_type
"""):
    year_totals.setdefault(f"{king} {year}", {})[typ] = [n, qty]

# ---- monthly inventory: running balance per group, chronological ----
# Order: the four reigns, year ascending, month 1-12. Starts at zero before
# the first month of the archive. Transfers are internal moves and are
# excluded, the same convention as the bars. Grain runs separately in sila.
inv_series = []
running = {g: 0 for g in GROUPS}
grain_running = 0
for king in KING_ORDER:
    for y in sorted({yy["year"] for yy in selector_years if yy["king"] == king}):
        key = f"{king} {y}"
        months = monthly.get(key, {mm: {"receipt": {}, "disbursement": {},
                                        "transfer": {}} for mm in range(1, 13)})
        for mm in range(1, 13):
            entry = {"king": king, "year": y, "month": mm, "groups": {}}
            for grp in GROUPS:
                rin = months[mm]["receipt"].get(grp, [0, 0])[1]
                out = months[mm]["disbursement"].get(grp, [0, 0])[1]
                entry["groups"][grp] = {
                    "open": running[grp], "in": rin, "out": out,
                    "close": running[grp] + rin - out}
                running[grp] += rin - out
            g_in = grain_monthly.get(key, {}).get(mm, [0, 0])[1]
            entry["grain"] = {"open": grain_running, "in": g_in,
                              "close": grain_running + g_in}
            grain_running += g_in
            inv_series.append(entry)

# ---- coverage numbers ----
overall = {typ: con.execute(
    "SELECT COUNT(*), SUM(qty) FROM transactions WHERE txn_type=?", (typ,)
).fetchone() for typ in ("receipt", "disbursement", "transfer")}
full_dated = con.execute("""
    SELECT COUNT(*),
           SUM(CASE WHEN tr.txn_type='receipt' THEN tr.qty ELSE 0 END),
           SUM(CASE WHEN tr.txn_type='disbursement' THEN tr.qty ELSE 0 END),
           SUM(CASE WHEN tr.txn_type='transfer' THEN tr.qty ELSE 0 END)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12 AND t.day BETWEEN 1 AND 30
""").fetchone()
nodata_tot = con.execute("""
    SELECT COUNT(*),
           SUM(CASE WHEN tr.txn_type='receipt' THEN tr.qty ELSE 0 END),
           SUM(CASE WHEN tr.txn_type='disbursement' THEN tr.qty ELSE 0 END),
           SUM(CASE WHEN tr.txn_type='transfer' THEN tr.qty ELSE 0 END)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12
      AND (t.day IS NULL OR t.day = 0 OR t.day > 30)
""").fetchone()
grain_total = con.execute("""
    SELECT COUNT(*), SUM(qty) FROM transactions
    WHERE commodity IN ('barley','eša-flour','sprinkling-flour')
""").fetchone()
grain_dated = con.execute("""
    SELECT COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE tr.commodity IN ('barley','eša-flour','sprinkling-flour')
      AND t.month BETWEEN 1 AND 12
""").fetchone()
register_total = sum(len(rows) for days in register.values() for rows in days.values())

# ---- reconciliation ----
errors = []

def msum(months_dict, typ, grain=False):
    tot_n = tot_q = 0
    for mm in range(1, 13):
        for grp, (n, q) in months_dict[mm][typ].items():
            tot_n += n
            tot_q += q
    return tot_n, tot_q

for typ, (n, qty) in overall.items():
    # Monthly bars are livestock only, so compare against the livestock
    # totals: receipts exclude the 32,160 sila of grain.
    livestock_qty = qty - (grain_total[1] if typ == "receipt" else 0)
    excl = con.execute("""
        SELECT SUM(tr.qty) FROM transactions tr JOIN tablets t ON tr.pn = t.pn
        WHERE (t.month IS NULL OR t.month = 0) AND tr.txn_type = ?
          AND tr.commodity NOT IN ('barley','eša-flour','sprinkling-flour')
    """, (typ,)).fetchone()[0] or 0
    orph = con.execute("""
        SELECT SUM(tr.qty) FROM transactions tr LEFT JOIN tablets t ON tr.pn = t.pn
        WHERE t.pn IS NULL AND tr.txn_type = ?
    """, (typ,)).fetchone()[0] or 0
    if msum(monthly_all, typ)[1] + excl + orph != livestock_qty:
        errors.append(f"{typ}: monthly={msum(monthly_all, typ)[1]} + no-month={excl} + orphan={orph} != livestock total={livestock_qty}")

# Amar-Suen 5 ground truth (all its transactions, dated or not).
as5 = con.execute("""
    SELECT tr.txn_type, COUNT(*), SUM(tr.qty)
    FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.king = 'Amar-Suen' AND t.year = 5
    GROUP BY tr.txn_type
""").fetchall()
as5d = {typ: (n, q) for typ, n, q in as5}
if (as5d.get("receipt", (0, 0))[1], as5d.get("disbursement", (0, 0))[1],
        as5d.get("transfer", (0, 0))[1]) != (25418, 54351, 4264):
    errors.append(f"Amar-Suen 5: {as5d} != 25418/54351/4264")

# Daily + nodata must equal monthly for every scope and month (per type).
for key in list(monthly.keys()):
    for mm in range(1, 13):
        for typ in ("receipt", "disbursement", "transfer"):
            m_q = sum(v[1] for v in monthly[key][mm][typ].values())
            m_n = sum(v[0] for v in monthly[key][mm][typ].values())
            d_q = d_n = 0
            for dk, dv in daily.get(key, {}).items():
                dm, _dd = dk.split("|")
                if int(dm) == mm:
                    d_n += dv[typ].get("sheep", [0, 0])[0] + dv[typ].get("goats", [0, 0])[0] + dv[typ].get("cattle", [0, 0])[0] + dv[typ].get("other", [0, 0])[0]
                    d_q += dv[typ].get("sheep", [0, 0])[1] + dv[typ].get("goats", [0, 0])[1] + dv[typ].get("cattle", [0, 0])[1] + dv[typ].get("other", [0, 0])[1]
            nd = nodata.get(key, {}).get(mm, {"receipt": {}, "disbursement": {}, "transfer": {}})[typ]
            nd_n = sum(v[0] for v in nd.values())
            nd_q = sum(v[1] for v in nd.values())
            if (d_n + nd_n, d_q + nd_q) != (m_n, m_q):
                errors.append(f"{key} m{mm} {typ}: daily+nodata=({d_n + nd_n},{d_q + nd_q}) != monthly=({m_n},{m_q})")

# Grain receipts in the monthly chart must be the grain total minus grain
# with no month recorded.
grain_month_tot = sum(v[1] for v in grain_all.values())
grain_nomonth = grain_total[1] - grain_dated[1]
if grain_month_tot + grain_nomonth != grain_total[1]:
    errors.append(f"grain: monthly={grain_month_tot} + no-month={grain_nomonth} != {grain_total[1]}")
if grain_total != (12, 32160):
    errors.append(f"grain total {grain_total} != (12, 32160)")

# Register rows must equal the full-dated transaction count for the four
# reigns, year > 0 (the register covers selector years only; "00", year 0,
# and "--" rows are excluded from it).
register_expected = con.execute("""
    SELECT COUNT(*) FROM transactions tr JOIN tablets t ON tr.pn = t.pn
    WHERE t.month BETWEEN 1 AND 12 AND t.day BETWEEN 1 AND 30
      AND t.king IN ('Šulgi', 'Amar-Suen', 'Šū-Suen', 'Ibbi-Suen')
      AND t.year > 0
""").fetchone()[0]
if register_total != register_expected:
    errors.append(f"register rows {register_total} != selector full-dated txns {register_expected}")

# Every register row must carry its original ATF line text, converted to
# cuneiform where the sign mapping is certain, ATF transliteration otherwise.
# A row that got no text, or whose ATF (commodity, qty) did not match the
# database, is a build failure.
if orig_failures:
    errors.append(f"original text: {len(orig_failures)} failures, e.g. {orig_failures[0]}")
if orig_cun + orig_atf != register_total:
    errors.append(f"original text: {orig_cun + orig_atf} rows got text != register {register_total}")

# Inventory final closing must equal dated-month receipts minus
# disbursements per group; grain closing must equal dated-month grain.
for grp in GROUPS:
    tot_in = sum(months[mm]["receipt"].get(grp, [0, 0])[1]
                 for months in [monthly[k] for k in monthly if k != "ALL"]
                 for mm in range(1, 13))
    tot_out = sum(months[mm]["disbursement"].get(grp, [0, 0])[1]
                  for months in [monthly[k] for k in monthly if k != "ALL"]
                  for mm in range(1, 13))
    # Only the four reigns feed the inventory series; "00" and year-0 rows
    # are excluded from it, so recompute over selector scopes only.
    sel_in = sum(monthly[k][mm]["receipt"].get(grp, [0, 0])[1]
                 for k in monthly if k != "ALL" and k.split(" ")[0] in KING_ORDER
                 and int(k.rsplit(" ", 1)[1]) > 0 for mm in range(1, 13))
    sel_out = sum(monthly[k][mm]["disbursement"].get(grp, [0, 0])[1]
                  for k in monthly if k != "ALL" and k.split(" ")[0] in KING_ORDER
                  and int(k.rsplit(" ", 1)[1]) > 0 for mm in range(1, 13))
    if running[grp] != sel_in - sel_out:
        errors.append(f"inventory {grp}: final close {running[grp]} != {sel_in} - {sel_out}")
if grain_running != sum(v[1] for k, gm in grain_monthly.items()
                         if k != "ALL" and k.split(" ")[0] in KING_ORDER
                         and int(k.rsplit(" ", 1)[1]) > 0
                         for v in gm.values()):
    errors.append(f"inventory grain: final close {grain_running} != selector dated grain")

# Monthly totals must match monthly-aggregates.csv exactly.
csv_monthly = {}
with open(MONTHLY_CSV, newline="") as f:
    for row in csv.DictReader(f):
        if row["scope"] == "all_years":
            csv_monthly[("ALL", int(row["month"]))] = row
        elif row["scope"] == "single_year":
            csv_monthly[(f"{row['king']} {row['year']}", int(row["month"]))] = row
for (scope, mm), row in csv_monthly.items():
    src = monthly.get(scope)
    if src is None:
        errors.append(f"CSV scope {scope} missing from monthly aggregates")
        continue
    lv_r_n = sum(v[0] for v in src[mm]["receipt"].values())
    lv_r_q = sum(v[1] for v in src[mm]["receipt"].values())
    d_n = sum(v[0] for v in src[mm]["disbursement"].values())
    d_q = sum(v[1] for v in src[mm]["disbursement"].values())
    t_n = sum(v[0] for v in src[mm]["transfer"].values())
    t_q = sum(v[1] for v in src[mm]["transfer"].values())
    g = grain_monthly.get(scope, {}).get(mm, [0, 0])
    got = (lv_r_n, lv_r_q, d_n, d_q, t_n, t_q, g[0], g[1])
    want = (int(row["livestock_receipts_n"]), int(row["livestock_receipts_qty"]),
            int(row["disbursements_n"]), int(row["disbursements_qty"]),
            int(row["transfers_n"]), int(row["transfers_qty"]),
            int(row["grain_receipts_n"]), int(row["grain_receipts_qty"]))
    if got != want:
        errors.append(f"CSV mismatch {scope} m{mm}: got {got} want {want}")

print("RECONCILIATION")
print(f"  overall: R={overall['receipt'][1]} D={overall['disbursement'][1]} T={overall['transfer'][1]} n={sum(v[0] for v in overall.values())} (expect 329036/574891/41734/59586)")
print(f"  Amar-Suen 5: R={as5d.get('receipt', (0, 0))[1]} D={as5d.get('disbursement', (0, 0))[1]} T={as5d.get('transfer', (0, 0))[1]} (expect 25418/54351/4264)")
print(f"  full-dated txns: {full_dated[0]} (R {full_dated[1]} / D {full_dated[2]} / T {full_dated[3]} qty)")
print(f"  month but no valid day: {nodata_tot[0]} txns (R {nodata_tot[1]} / D {nodata_tot[2]} / T {nodata_tot[3]} qty)")
print(f"  full-dated + nodata = {full_dated[0] + nodata_tot[0]} (expect 53748)")
print(f"  register rows: {register_total} in {len(register)} year files")
print(f"  register original text: {orig_cun} cuneiform / {orig_atf} ATF fallback "
      f"of {register_total} rows"
      + (f" ({100.0 * orig_cun / register_total:.1f}% cuneiform)" if register_total else ""))
print(f"  grain: {grain_total[0]} receipts, {grain_total[1]} sila; dated-month grain {grain_dated[1]} sila")
print(f"  inventory final closing: " + ", ".join(f"{g} {running[g]}" for g in GROUPS) + f"; grain {grain_running} sila")
print(f"  inventory months in series: {len(inv_series)}")
if errors:
    print("MISMATCH:")
    for e in errors:
        print("  " + e)
    sys.exit(1)
print("  OK: all totals reconcile.")

# ---- write calendar.js ----
reg_files = {f"{y['king']} {y['year']}": f"{SLUG[y['king']]}_{y['year']}"
             for y in selector_years}
data = {
    "month_names": {str(m): MONTH_NAMES[m] for m in range(1, 13)},
    "month_labels": {str(m): CUN.MONTH_LABELS[m] for m in range(1, 13)},
    "king_cun": CUN.KING_CUN,
    "groups": [{"id": g, "label": GROUP_LABELS[g],
                "in_color": GROUP_COLORS[g][0],
                "out_color": GROUP_COLORS[g][1]} for g in GROUPS],
    "selector_years": selector_years,
    "reg_files": reg_files,
    "monthly_groups": monthly,
    "grain_monthly": grain_monthly,
    "day_nodata": nodata,
    "inventory": inv_series,
    "year_totals": year_totals,
    "totals": {typ: {"n": overall[typ][0], "qty": overall[typ][1]}
               for typ in overall},
    "coverage": {
        "full_dated_n": full_dated[0],
        "full_dated_qty": {"receipt": full_dated[1], "disbursement": full_dated[2],
                           "transfer": full_dated[3]},
        "nodata_n": nodata_tot[0],
        "nodata_qty": {"receipt": nodata_tot[1], "disbursement": nodata_tot[2],
                       "transfer": nodata_tot[3]},
        "charted_month_n": full_dated[0] + nodata_tot[0],
    },
    "grain_total": {"n": grain_total[0], "qty": grain_total[1]},
    "notes": {
        "day": "day 1-30 only; day 0 or NULL means no day recorded; two tablets carry day 32 and 34 and are counted as no valid day",
        "inventory": "running balance starts at zero before the first month of the archive; transfers excluded as internal moves",
        "groups": "bars are livestock head; grain (sila) is listed separately and never plotted",
    },
}
OUT_JS.write_text("window.CALENDAR = " + json.dumps(data, ensure_ascii=False) + ";\n")

# ---- write register files ----
REG_DIR.mkdir(exist_ok=True)
for y in selector_years:
    key = f"{y['king']} {y['year']}"
    fname = REG_DIR / f"{reg_files[key]}.js"
    var = "REGISTER_" + reg_files[key].replace("-", "_")
    fname.write_text(f"window.{var} = " +
                     json.dumps(register.get(key, {}), ensure_ascii=False) + ";\n")

# ---- transparency CSVs ----
with open(OUT_DAILY_CSV, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["king", "year", "month", "month_name", "day", "group",
                "receipts_n", "receipts_qty", "disbursements_n",
                "disbursements_qty", "transfers_n", "transfers_qty"])
    for key in sorted(daily, key=lambda k: (KING_ORDER.index(k.split(" ")[0])
                                            if k.split(" ")[0] in KING_ORDER else 9,
                                            k)):
        if key == "ALL":
            continue
        king, year = key.rsplit(" ", 1)
        for daykey in sorted(daily[key], key=lambda d: (int(d.split("|")[0]), int(d.split("|")[1]))):
            mm, dd = (int(x) for x in daykey.split("|"))
            dv = daily[key][daykey]
            for grp in GROUPS:
                r = dv["receipt"].get(grp, [0, 0])
                d = dv["disbursement"].get(grp, [0, 0])
                t = dv["transfer"].get(grp, [0, 0])
                if r[0] + d[0] + t[0] == 0:
                    continue
                w.writerow([king, year, mm, MONTH_NAMES[mm], dd, grp,
                            r[0], r[1], d[0], d[1], t[0], t[1]])

with open(OUT_MONTHLY_CSV, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["scope", "king", "year", "month", "month_name", "group",
                "receipts_n", "receipts_qty", "disbursements_n",
                "disbursements_qty", "transfers_n", "transfers_qty"])
    for key in sorted(monthly, key=lambda k: (0 if k == "ALL" else 1, k)):
        king, year = ("", "") if key == "ALL" else key.rsplit(" ", 1)
        for mm in range(1, 13):
            for grp in GROUPS:
                r = monthly[key][mm]["receipt"].get(grp, [0, 0])
                d = monthly[key][mm]["disbursement"].get(grp, [0, 0])
                t = monthly[key][mm]["transfer"].get(grp, [0, 0])
                w.writerow([key, king, year, mm, MONTH_NAMES[mm], grp,
                            r[0], r[1], d[0], d[1], t[0], t[1]])

with open(OUT_INV_CSV, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["king", "year", "month", "month_name", "group",
                "opening", "inflows", "outflows", "net", "closing", "unit"])
    for e in inv_series:
        for grp in GROUPS:
            g = e["groups"][grp]
            w.writerow([e["king"], e["year"], e["month"], MONTH_NAMES[e["month"]],
                        grp, g["open"], g["in"], g["out"], g["in"] - g["out"],
                        g["close"], "head"])
        g = e["grain"]
        w.writerow([e["king"], e["year"], e["month"], MONTH_NAMES[e["month"]],
                    "grain", g["open"], g["in"], 0, g["in"], g["close"], "sila"])

print(f"wrote {OUT_JS}")
print(f"wrote {len(reg_files)} register files in {REG_DIR}")
print(f"wrote {OUT_DAILY_CSV}")
print(f"wrote {OUT_MONTHLY_CSV}")
print(f"wrote {OUT_INV_CSV}")
