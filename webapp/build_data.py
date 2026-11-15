#!/usr/bin/env python3
"""Export ledger SQLite data to JS files for the static QuickBooks-style web app.

Usage: python3 build_data.py [--archive drehem|umma|girsu]   (default: drehem)

Drehem output is byte-identical to the original single-archive script.
Provincial archives (Umma/Girsu) apply forensic-screening requirements:
  - is_total=1 (subtotal) rows excluded from every aggregate and the register
  - Girsu: pre-Ur-III kings excluded (Ur III kings + undated only)
  - no entity-level outputs (entity tables corrupted: unit names as "officials")
"""
import sqlite3, json, os, math, argparse

REPO = os.path.expanduser("~/workspace/drehem-ledger")

# --- canonical king mapping (Ur III) ---
KINGS = {
    "Šulgi":     ("Šulgi", 0),
    "Amar-Suen": ("Amar-Suen", 48),
    # manual-parse variant spelling of Amar-Suen (IM212750, sbv2026-manual)
    "Amar-Suena": ("Amar-Suen", 48),
    "Šū-Suen":   ("Shu-Suen", 57),
    "Ibbi-Suen": ("Ibbi-Suen", 66),
}
UR3_KINGS = tuple(KINGS.keys())
# pre-Ur-III / non-Ur-III kings found in provincial archives (forensic screening)
PRE_UR3_KINGS = (
    "Lugalanda", "Urukagina", "Urukagina_e", "Urukagina_l", "Enentarzi",
    "Enmetena", "Enannatum1", "Gudea", "Naramsin", "Shar-kali-sharri",
    "Rim-Sin", "Samsu-iluna", "Kaku", "Lu-Baba", "Lugula", "Nammahni",
    "Pirigme", "Ur-Abba", "Ur-abba", "Ur-Mama", "Ur-Ningirsu", "Sabium",
)

def abs_year(king, year):
    if king in KINGS and year:
        return KINGS[king][1] + year
    return None

def disp_king(king):
    return KINGS.get(king, (king, 0))[0]

# --- commodity glossary: code -> (english, account type, unit) ---
COMMODITY_INFO = {
    # livestock (Drehem glossary, preserved)
    "udu": ("sheep", "Livestock", "head"), "u8": ("ewe", "Livestock", "head"),
    "sila4": ("lamb", "Livestock", "head"), "kir11": ("suckling lamb", "Livestock", "head"),
    "masz2": ("goat", "Livestock", "head"), "masz": ("goat", "Livestock", "head"),
    "ud5": ("she-goat", "Livestock", "head"), "masz-da3": ("gazelle", "Livestock", "head"),
    "gu4": ("ox", "Livestock", "head"), "ab2": ("cow", "Livestock", "head"),
    "amar": ("calf", "Livestock", "head"), "gukkal": ("fat-tailed sheep", "Livestock", "head"),
    "lulim": ("red deer", "Livestock", "head"), "szeg9-bar": ("wild goat", "Livestock", "head"),
    "uz": ("duck", "Livestock", "head"), "dara4": ("dara4 (unidentified)", "Livestock", "head"),
    "dusu2": ("dusu2 (unidentified livestock)", "Livestock", "head"),
    # grain & food
    "sze": ("barley", "Grain", "sila3"), "ziz2": ("emmer wheat", "Grain", "sila3"),
    # literal commodity codes as parsed on the five manually added IM tablets
    "barley": ("barley", "Grain", "sila3"),
    "eša-flour": ("eša flour", "Grain", "sila3"),
    "sprinkling-flour": ("sprinkling flour", "Grain", "sila3"),
    "gig": ("wheat", "Grain", "sila3"), "dabin": ("semolina", "Grain", "sila3"),
    "ninda": ("bread", "Grain", "sila3"), "munu4": ("malt", "Grain", "sila3"),
    "bappir": ("beer-bread", "Grain", "sila3"),
    # drink / oil / dairy
    "kasz": ("beer", "Beverages", "sila3"), "i3": ("oil", "Oils", "sila3"),
    "ga": ("milk", "Dairy", "sila3"),
    # labor & land
    "labor-days": ("labor days", "Labor", "labor-days"),
    "GAN2": ("field area", "Land", "sar"),
    # textiles & fiber
    "tug2": ("garments", "Textiles", "count"), "siki": ("wool", "Textiles", "count"),
    "gu2": ("flax", "Fiber", "count"),
    # materials / produce / other
    "gi": ("reeds", "Materials", "count"), "esir2": ("bitumen", "Materials", "count"),
    "naga": ("potash/alkali", "Materials", "sila3"),
    "szum2": ("garlic", "Produce", "sila3"),
    "ku6": ("fish", "Fisheries", "count"),
    "ku3": ("silver", "Metal", "gin2"), "uruda": ("copper", "Metal", "count"),
}
def cinfo(code):
    return COMMODITY_INFO.get(code, (code, "Other", "?"))

UNIT_SHORT = {"head": "head", "sila3": "sila", "sar": "sar", "count": "count",
              "labor-days": "days", "gin2": "gin₂", "?": ""}

ARCHIVES = {
    "drehem": {
        "db": "ledger/drehem-ledger.db", "out": "webapp/data",
        "title": "Puzriš-Dagan (Drehem)", "short": "Drehem",
        "sub": "the livestock clearinghouse of the Ur III state",
        "validated": True, "has_entities": True, "has_aging": True,
        "filter_totals": False, "exclude_pre_ur3": False,
        "unit_word": "head", "qty_phrase": "head of livestock",
    },
    "umma": {
        "db": "sources/umma-ledger/umma-ledger.db", "out": "webapp/data/umma",
        "title": "Umma", "short": "Umma",
        "sub": "provincial administration — grain, labor, livestock & land",
        "validated": False, "has_entities": False, "has_aging": False,
        "filter_totals": True, "exclude_pre_ur3": True,
        "unit_word": "units", "qty_phrase": "mixed units",
    },
    "girsu": {
        "db": "sources/girsu-ledger/girsu-ledger.db", "out": "webapp/data/girsu",
        "title": "Girsu", "short": "Girsu",
        "sub": "provincial administration — grain, labor, livestock & land",
        "validated": False, "has_entities": False, "has_aging": False,
        "filter_totals": True, "exclude_pre_ur3": True,
        "unit_word": "units", "qty_phrase": "mixed units",
    },
}

def js_write(path, varname, obj):
    with open(path, "w") as f:
        f.write(f"var {varname} = ")
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")

def build(archive):
    cfg = ARCHIVES[archive]
    DB = os.path.join(REPO, cfg["db"])
    OUT = os.path.join(REPO, cfg["out"])
    CHUNK = os.path.join(OUT, "txn")
    os.makedirs(CHUNK, exist_ok=True)

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # forensic filters: subtotal rows excluded; (Girsu/Umma) pre-Ur-III kings excluded
    TOT = "AND (is_total IS NULL OR is_total = 0)" if cfg["filter_totals"] else ""
    UR3 = ("AND (king IS NULL OR king NOT IN (%s))" % ",".join("?" * len(PRE_UR3_KINGS))
           if cfg["exclude_pre_ur3"] else "")
    UR3P = list(PRE_UR3_KINGS) if cfg["exclude_pre_ur3"] else []
    # Drehem is a livestock book (head). Five manually parsed tablets
    # (IM202853, IM203542, IM204157, IM206598, IM212750) add grain/flour
    # receipts measured in sila; netting sila against head would corrupt
    # every summed money figure, so validated-ledger quantity aggregates
    # use livestock commodities only. Counts always cover all rows.
    LV_CODES = tuple(k for k, v in COMMODITY_INFO.items() if v[1] == "Livestock")
    LVF = ("AND commodity IN (%s)" % ",".join("?" * len(LV_CODES))) if cfg["validated"] else ""
    LVP = list(LV_CODES) if cfg["validated"] else []
    def q(sql, params=()):
        return cur.execute(sql.replace("{TOT}", TOT).replace("{UR3}", UR3).replace("{LVF}", LVF), tuple(params) + tuple(UR3P))

    # ---------- summary ----------
    n_txn = q("SELECT COUNT(*) c FROM transactions WHERE 1=1 {TOT} {UR3}").fetchone()["c"]
    n_tab = cur.execute("SELECT COUNT(*) c FROM tablets").fetchone()["c"]
    n_ent = cur.execute("SELECT COUNT(*) c FROM entities").fetchone()["c"]
    dated = q("SELECT COUNT(*) c FROM transactions WHERE king IS NOT NULL AND king NOT IN ('00','--') {TOT} {UR3}").fetchone()["c"]
    totals = {r["txn_type"]: (r["c"], r["q"]) for r in q(
        "SELECT txn_type, COUNT(*) c, SUM(qty) q FROM transactions WHERE 1=1 {TOT} {UR3} GROUP BY txn_type")}
    rec, dis, tra = totals.get("receipt", (0, 0)), totals.get("disbursement", (0, 0)), totals.get("transfer", (0, 0))
    # Livestock-only quantities for validated ledgers (see LVF note above):
    # counts stay over all rows, quantities stay in head.
    non_lv = []
    if cfg["validated"]:
        lvq = {r["txn_type"]: (r["c"], r["q"]) for r in q(
            "SELECT txn_type, COUNT(*) c, SUM(qty) q FROM transactions WHERE 1=1 {LVF} {TOT} {UR3} GROUP BY txn_type", LVP)}
        rec = (rec[0], lvq.get("receipt", (0, 0))[1])
        dis = (dis[0], lvq.get("disbursement", (0, 0))[1])
        tra = (tra[0], lvq.get("transfer", (0, 0))[1])
        non_lv = [{"commodity": r["commodity"], "type": r["txn_type"], "n": r["c"], "qty": r["q"]} for r in q(
            "SELECT commodity, txn_type, COUNT(*) c, SUM(qty) q FROM transactions "
            "WHERE commodity NOT IN (%s) {TOT} {UR3} GROUP BY commodity, txn_type" % ",".join("?" * len(LV_CODES)), LV_CODES)]
    rows = q("SELECT king, MIN(year) mn, MAX(year) mx FROM transactions WHERE king IN %s AND year>0 {TOT} {UR3} GROUP BY king"
             % str(UR3_KINGS)).fetchall()
    absmin = min(abs_year(r["king"], r["mn"]) for r in rows)
    absmax = max(abs_year(r["king"], r["mx"]) for r in rows)
    rmin = min(rows, key=lambda r: abs_year(r["king"], r["mn"]))
    rmax = max(rows, key=lambda r: abs_year(r["king"], r["mx"]))

    # NOTE: for drehem the key order and set below must stay exactly as the
    # original script so summary.js remains byte-identical.
    summary = {
        "tablets": n_tab, "transactions": n_txn, "entities": n_ent,
        "datedPct": round(100 * dated / n_txn, 1) if n_txn else 0,
    }
    PROV = not cfg["validated"]
    if cfg["validated"]:
        deficit = (dis[1] or 0) - (rec[1] or 0)
        summary.update({
            "receipts": {"n": rec[0], "qty": rec[1]},
            "disbursements": {"n": dis[0], "qty": dis[1]},
            "transfers": {"n": tra[0], "qty": tra[1]},
            "deficit": deficit, "deficitPct": round(100 * deficit / dis[1], 1) if dis[1] else 0,
            "absMin": absmin, "absMax": absmax,
            "rangeLabel": "Šulgi 26 – Ibbi-Suen 4 (c. 2070–2000 BCE)",
        })
        if non_lv:
            summary["nonLivestock"] = non_lv
    else:
        by_unit = []
        for r in q("""SELECT unit,
                SUM(CASE WHEN txn_type='receipt' THEN qty ELSE 0 END) ri,
                SUM(CASE WHEN txn_type='disbursement' THEN qty ELSE 0 END) dn
                FROM transactions WHERE 1=1 {TOT} {UR3} GROUP BY unit ORDER BY (ri+dn) DESC"""):
            by_unit.append({"unit": r["unit"], "unitLabel": UNIT_SHORT.get(r["unit"], r["unit"] or ""),
                            "receipts": r["ri"] or 0, "disbursements": r["dn"] or 0})
        un = q("SELECT COUNT(*) c, SUM(qty) s FROM transactions WHERE txn_type='unassigned' {TOT} {UR3}").fetchone()
        n_ex_tot = q("SELECT COUNT(*) c FROM transactions WHERE NOT (is_total IS NULL OR is_total = 0) {UR3}").fetchone()["c"] if cfg["filter_totals"] else 0
        n_ex_pre = cur.execute("SELECT COUNT(*) c FROM transactions WHERE king IN (%s)" % ",".join("?" * len(PRE_UR3_KINGS)), PRE_UR3_KINGS).fetchone()["c"] if cfg["exclude_pre_ur3"] else 0
        # identical lines repeated on the same tablet (same commodity,
        # quantity, and parties): the measurable floor for clause-split
        # parse duplication. Larger same-key groups are mostly legitimate
        # repetition (rosters, recurring rations), not parse errors.
        dup_groups = q("SELECT COUNT(*) c, COUNT(DISTINCT raw_text) d FROM transactions "
                       "WHERE 1=1 {TOT} {UR3} GROUP BY pn, commodity, qty, from_eid, to_eid HAVING c>1").fetchall()
        dup_ident = sum(r["c"] for r in dup_groups if r["d"] == 1)
        # us2-sa following-year dates from the catalog (e.g. Sulgi 49):
        # real year formulae, numbered past the reign's end by convention.
        us2_n = cur.execute("""
            SELECT COUNT(*) c FROM transactions t JOIN tablets tb ON tb.pn=t.pn
            WHERE t.is_total=0 AND t.date_source='catalog' AND tb.date_note LIKE ?
            AND ((t.king='Šulgi' AND t.year>48) OR (t.king='Amar-Suen' AND t.year>9)
                 OR (t.king='Šū-Suen' AND t.year>9) OR (t.king='Ibbi-Suen' AND t.year>24))""",
            ['%us2%']).fetchone()["c"]
        summary.update({
            "byUnit": by_unit,
            "unassigned": {"n": un["c"], "qty": un["s"] or 0},
            "excludedTotals": n_ex_tot,
            "excludedPreUr3": n_ex_pre,
            "dupIdenticalPct": round(100 * dup_ident / n_txn, 1) if n_txn else 0,
            "us2saN": us2_n,
            "absMin": absmin, "absMax": absmax,
            "rangeLabel": "%s %d – %s %d (Ur III)" % (disp_king(rmin["king"]), rmin["mn"], disp_king(rmax["king"]), rmax["mx"]),
        })
    js_write(f"{OUT}/summary.js", "QB_SUMMARY", summary)

    # ---------- chart of accounts ----------
    accts = []
    for r in q("SELECT commodity, COUNT(*) c, SUM(qty) q FROM transactions WHERE 1=1 {TOT} {UR3} GROUP BY commodity ORDER BY q DESC"):
        code = r["commodity"]
        nm, typ, unit = cinfo(code)
        # drehem object shape kept exactly (code,name,type,txns,qty)
        acct = {"code": code, "name": nm, "type": typ, "txns": r["c"], "qty": r["q"]}
        if PROV:
            acct["unit"] = unit
            acct["unitLabel"] = UNIT_SHORT.get(unit, unit)
        accts.append(acct)
    js_write(f"{OUT}/accounts.js", "QB_ACCOUNTS", accts)

    # ---------- P&L by year ----------
    pl = []
    for r in q("""SELECT king, year,
        SUM(CASE WHEN txn_type='receipt' THEN qty ELSE 0 END) ri,
        SUM(CASE WHEN txn_type='receipt' THEN 1 ELSE 0 END) rn,
        SUM(CASE WHEN txn_type='disbursement' THEN qty ELSE 0 END) do,
        SUM(CASE WHEN txn_type='disbursement' THEN 1 ELSE 0 END) dn,
        SUM(CASE WHEN txn_type IN ('transfer','internal') THEN qty ELSE 0 END) tq
        FROM transactions WHERE king IN %s AND year>0 {LVF} {TOT} {UR3}
        GROUP BY king, year ORDER BY 1,2""" % str(UR3_KINGS), LVP):
        a = abs_year(r["king"], r["year"])
        pl.append({"king": disp_king(r["king"]), "year": r["year"], "abs": a,
                   "income": r["ri"] or 0, "incomeN": r["rn"],
                   "expense": r["do"] or 0, "expenseN": r["dn"],
                   "transfers": r["tq"] or 0, "net": (r["ri"] or 0) - (r["do"] or 0)})
    js_write(f"{OUT}/pl.js", "QB_PL", pl)

    # ---------- trial balance ----------
    tb = []
    for r in q("""SELECT commodity,
        SUM(CASE WHEN txn_type IN ('receipt','transfer','internal') THEN qty ELSE 0 END) dr,
        SUM(CASE WHEN txn_type IN ('disbursement','transfer','internal') THEN qty ELSE 0 END) cr,
        COUNT(*) c FROM transactions WHERE 1=1 {LVF} {TOT} {UR3} GROUP BY commodity ORDER BY dr DESC""", LVP):
        nm, typ, unit = cinfo(r["commodity"])
        # drehem object shape kept exactly (code,name,dr,cr,n)
        t = {"code": r["commodity"], "name": nm,
             "dr": r["dr"] or 0, "cr": r["cr"] or 0, "n": r["c"]}
        if PROV:
            t["type"] = typ
            t["unitLabel"] = UNIT_SHORT.get(unit, unit)
        tb.append(t)
    js_write(f"{OUT}/trial_balance.js", "QB_TB", tb)

    # ---------- trial balance by year ----------
    tby = []
    for r in q("""SELECT king, year, commodity,
        SUM(CASE WHEN txn_type IN ('receipt','transfer','internal') THEN qty ELSE 0 END) dr,
        SUM(CASE WHEN txn_type IN ('disbursement','transfer','internal') THEN qty ELSE 0 END) cr
        FROM transactions WHERE king IN %s AND year>0 {LVF} {TOT} {UR3}
        GROUP BY king, year, commodity""" % str(UR3_KINGS), LVP):
        tby.append({"abs": abs_year(r["king"], r["year"]), "code": r["commodity"],
                    "dr": r["dr"] or 0, "cr": r["cr"] or 0})
    js_write(f"{OUT}/tb_year.js", "QB_TB_YEAR", tby)

    # ---------- general ledger summaries ----------
    gl = []
    for a in accts:
        c = a["code"]
        r = q("SELECT COUNT(*) n, SUM(qty) q FROM transactions WHERE commodity=? {TOT} {UR3}", (c,)).fetchone()
        # drehem object shape kept exactly (code,name,txns,qty,topTo,topFrom,byYear)
        item = {"code": c, "name": a["name"], "txns": r["n"], "qty": r["q"]}
        if PROV:
            item["type"] = a.get("type", "Other")
            item["unit"] = a.get("unit", "?")
            item["unitLabel"] = a.get("unitLabel", "")
        if cfg["has_entities"]:
            cp = q("""SELECT e.canon nm, SUM(t.qty) q FROM transactions t
                LEFT JOIN entities e ON t.to_eid=e.eid WHERE t.commodity=? {TOT} {UR3}
                GROUP BY e.canon ORDER BY q DESC LIMIT 5""", (c,)).fetchall()
            cp2 = q("""SELECT e.canon nm, SUM(t.qty) q FROM transactions t
                LEFT JOIN entities e ON t.from_eid=e.eid WHERE t.commodity=? {TOT} {UR3}
                GROUP BY e.canon ORDER BY q DESC LIMIT 5""", (c,)).fetchall()
            item["topTo"] = [{"n": x["nm"], "q": x["q"]} for x in cp]
            item["topFrom"] = [{"n": x["nm"], "q": x["q"]} for x in cp2]
        else:
            item["topTo"] = []
            item["topFrom"] = []
        yr = q("""SELECT king, year, SUM(qty) q FROM transactions
            WHERE commodity=? AND king IN %s AND year>0 {TOT} {UR3}
            GROUP BY king, year""" % str(UR3_KINGS), (c,)).fetchall()
        item["byYear"] = [{"abs": abs_year(x["king"], x["year"]), "q": x["q"]} for x in yr]
        gl.append(item)
    js_write(f"{OUT}/gl.js", "QB_GL", gl)

    # ---------- AR / AP aging (Drehem only: provincial entity tables corrupted) ----------
    if cfg["has_aging"]:
        MAXABS = absmax
        def bucket(last):
            age = MAXABS - last
            if age <= 2: return "Current"
            if age <= 10: return "3–10 yrs"
            if age <= 20: return "11–20 yrs"
            return "20+ yrs"
        LIVESTOCK = [k for k, v in COMMODITY_INFO.items() if v[1] == "Livestock"]
        rows = cur.execute("""SELECT b.eid, e.canon nm, e.etype tp,
            SUM(b.inflow - b.outflow) net,
            MAX(CASE WHEN b.king='Šulgi' THEN b.year
                     WHEN b.king='Amar-Suen' THEN 48+b.year
                     WHEN b.king='Šū-Suen' THEN 57+b.year
                     WHEN b.king='Ibbi-Suen' THEN 66+b.year ELSE NULL END) lastabs,
            (SELECT commodity FROM balances b2 WHERE b2.eid=b.eid
             GROUP BY commodity ORDER BY SUM(ABS(b2.inflow-b2.outflow)) DESC LIMIT 1) topc
            FROM balances b JOIN entities e ON b.eid=e.eid
            WHERE b.commodity IN ({}) AND b.king IN ('Šulgi','Amar-Suen','Šū-Suen','Ibbi-Suen')
            GROUP BY b.eid HAVING net != 0""".format(",".join("?" * len(LIVESTOCK))), LIVESTOCK).fetchall()
        ar, ap = [], []
        for r in rows:
            item = {"name": r["nm"], "type": r["tp"], "net": r["net"],
                    "vintage": bucket(r["lastabs"]) if r["lastabs"] else "Unknown",
                    "commodity": cinfo(r["topc"])[0]}
            (ar if r["net"] > 0 else ap).append(item)
        ar.sort(key=lambda x: -x["net"]); ap.sort(key=lambda x: x["net"])
        js_write(f"{OUT}/aging.js", "QB_AR", ar[:60])
        with open(f"{OUT}/aging_ap.js", "w") as f:
            f.write("var QB_AP = "); json.dump(ap[:60], f, ensure_ascii=False, separators=(",", ":")); f.write(";")
    else:
        ar, ap = [], []

    # ---------- entities (for filter dropdown; empty for provincial: corrupted) ----------
    if cfg["has_entities"]:
        ents = [{"eid": r["eid"], "name": r["canon"], "type": r["etype"], "n": r["n_attest"]}
                for r in cur.execute("SELECT eid, canon, etype, n_attest FROM entities ORDER BY n_attest DESC LIMIT 300")]
    else:
        ents = []
    js_write(f"{OUT}/entities.js", "QB_ENTITIES", ents)

    # ---------- transaction chunks ----------
    CH = 2500
    rows = q("""SELECT t.txn_id, t.pn, t.king, t.year, e1.canon f, e2.canon o,
        t.commodity, t.qty, t.txn_type
        FROM transactions t LEFT JOIN entities e1 ON t.from_eid=e1.eid
        LEFT JOIN entities e2 ON t.to_eid=e2.eid WHERE 1=1 {TOT} {UR3} ORDER BY t.txn_id""").fetchall()
    n_chunks = math.ceil(len(rows) / CH)
    for i in range(n_chunks):
        seg = rows[i * CH:(i + 1) * CH]
        arr = [[r["txn_id"], r["pn"], disp_king(r["king"]) if r["king"] else None, r["year"],
                abs_year(r["king"], r["year"]), r["f"], r["o"], r["commodity"], r["qty"], r["txn_type"]]
               for r in seg]
        js_write(f"{CHUNK}/chunk_{i:02d}.js", f"TXN_CHUNK_{i:02d}", arr)
    with open(f"{OUT}/chunks.js", "w") as f:
        f.write(f"var QB_CHUNKS = {n_chunks};")

    # ---------- archive metadata ----------
    if cfg["validated"]:
        banner = None
        preset_all = "All years (Šulgi 26 – Ibbi-Suen 4)"
    else:
        excl = []
        if cfg["filter_totals"]:
            excl.append("%s subtotal lines excluded" % f"{summary['excludedTotals']:,}")
        if cfg["exclude_pre_ur3"] and summary["excludedPreUr3"]:
            excl.append("%s pre-Ur-III transactions excluded (Ur III kings only)" % f"{summary['excludedPreUr3']:,}")
        banner = ("Provisional data — first-pass parse (forensic verdict: CAUTION). "
                  "Entity tables are corrupted (units of measure appear as 'officials'), so official-level "
                  "views are disabled. %s%% of transactions lack a type assignment; ~7–10%% are clause-split "
                  "duplicates. %s. Livestock figures show Drehem-like precision; converted grain/area volumes "
                  "are parser-normalized. Dated coverage: %s%%."
                  % (round(100 * summary["unassigned"]["n"] / n_txn, 1) if n_txn else 0,
                     "; ".join(excl), summary["datedPct"]))
        preset_all = "All years (%s)" % summary["rangeLabel"]
    meta = {
        "archive": archive, "title": cfg["title"], "short": cfg["short"], "sub": cfg["sub"],
        "totalTxns": n_txn, "txnPath": "data/txn" if archive == "drehem" else f"data/{archive}/txn",
        "validated": cfg["validated"], "hasEntities": cfg["has_entities"], "hasAging": cfg["has_aging"],
        "unitWord": cfg["unit_word"], "qtyPhrase": cfg["qty_phrase"],
        "presetAllLabel": preset_all, "banner": banner,
        "sideFoot": "Reconstructed from %s cuneiform tablets · CDLI" % f"{n_tab:,}",
    }
    js_write(f"{OUT}/meta.js", "QB_META", meta)

    print(f"[{archive}] chunks: {n_chunks}, txns: {len(rows)}, AR: {len(ar)}, AP: {len(ap)}")
    print(f"[{archive}] summary:", json.dumps(summary, ensure_ascii=False)[:300])
    con.close()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", choices=list(ARCHIVES), default="drehem")
    args = ap.parse_args()
    build(args.archive)
