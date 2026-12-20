# Cross-Archive Entity Resolution — Round 3 (Bootstrapped + Network Evidence)

**Date:** 2026-10-10
**Method:** Expanded normalizer (R1+R2 variants) + real date-overlap verification + Veldhuis network co-occurrence fingerprints
**Output DB:** `sources/cross-archive-entities-round3.db` (read-only on all inputs)
**Directive:** Precision over recall (Charles). Name match alone never merges.

## Summary

Round 3 combines all 806 verified entities' spelling variants into an expanded
normalizer, adds **real date-range overlap checking** (king+year → ordinal timeline,
not just era), and layers in **network co-occurrence fingerprints** from Veldhuis's
Sumerian network data as corroborating evidence.

**New verified merges: 167** (145 new groups + 23 third-archive completions for R1 2-archive entities)
**Updated total: 973 cross-archive entities** (755 R1 + 51 R2 + 167 R3, zero overlap)
**Review queue: 1,398** flagged (not merged)

## What's New in Round 3

### 1. Expanded Normalizer
Built from all 806 verified groups' variant spellings (not just R1's 755).
New equivalence rules from R2's Girsu/Umma-native variants:
szusz3=szusz, giri3=giri, sa6=sa, gar3=gar, kiszib3=kiszib, szar2=szar,
plus aggressive case-ending stripping (-sze3, -ka, -ta, -me, -ne, -ke4-ne).

### 2. Real Date-Overlap Verification (stricter than R2)
R2 used era-level checking. R3 computes per-entity date ranges from transactions
(king+year → ordinal timeline spanning pre-Ur III through post-Ur III) and requires
**actual range intersection**, not just same-era. Non-overlapping ranges = hard reject.
This caught era-mismatch false merges that era-checking alone would miss.

### 3. Network Co-Occurrence Fingerprints (Charles's insight)
Veldhuis's network data: 10 CSVs, 552K rows, lemma/normalization/P_Number/neighbors.
- 98% of network tablets are Drehem (13,687/13,964) — Girsu/Umma barely covered
- Built tablet-level co-occurrence fingerprints for 6,529 entities across all archives
- Merged Veldhuis neighbor data (2,899 Drehem entities) with our transaction co-occurrence
- Calibration: shared-associate intersect ≥3 has 8x lift (10.2% verified vs 1.3% random)

**Finding:** Network overlap is a valid *supporting* signal but too sparse to be primary.
Only ~19% of candidates have fingerprints on 2+ archive sides. 31 of 167 verified
merges gained network confirmation. Zero review items were promoted solely on network
evidence — correctly, per precision-first directive.

### 4. Third-Archive Completions
23 of R1's 500 two-archive entities gained a verified third-archive member using
the expanded normalizer + strict date-overlap requirement.

## Verified Merges: 167

| Metric | Value |
|--------|-------|
| Total verified | 167 |
| 3-archive | 104 |
| 2-archive | 63 |
| Avg confidence | 0.821 |
| With network evidence | 30 |

### Top 10 by confidence
- **abmah** [drehem,girsu,umma] — 0.99
- **agaus** [drehem,girsu,umma] — 0.99
- **engar** [drehem,girsu,umma] — 0.99
- **gukal** [drehem,girsu,umma] — 0.99
- **igienlil** [drehem,girsu,umma] — 0.99
- **puzureszdar** [drehem,girsu,umma] — 0.99
- **szadu** [drehem,girsu,umma] — 0.99
- **urbab** [drehem,girsu,umma] — 0.99
- **urnig** [drehem,girsu,umma] — 0.99
- **urigalim** [drehem,girsu,umma] — 0.99

### Merges with network confirmation (top 10)
- **abmah** [drehem,girsu,umma] — 0.99 — E-net: weak network overlap (2 shared associates: drehem×girsu: 2 shared; girsu×umma: 2 shared) (+0.05)
- **agaus** [drehem,girsu,umma] — 0.99 — E-net: strong network overlap (7 shared associates: drehem×girsu: 4 shared; drehem×umma: 7 shared; girsu×umma: 1 shared) (+0.15)
- **engar** [drehem,girsu,umma] — 0.99 — E-net: moderate network overlap (4 shared associates: drehem×umma: 4 shared) (+0.10)
- **gukal** [drehem,girsu,umma] — 0.99 — E-net: strong network overlap (10 shared associates: drehem×girsu: 10 shared; girsu×umma: 3 shared) (+0.15)
- **szadu** [drehem,girsu,umma] — 0.99 — E-net: strong network overlap (5 shared associates: girsu×umma: 5 shared) (+0.15)
- **urbab** [drehem,girsu,umma] — 0.99 — E-net: strong network overlap (24 shared associates: drehem×girsu: 24 shared; drehem×umma: 1 shared; girsu×umma: 3 shared) (+0.15)
- **urnig** [drehem,girsu,umma] — 0.99 — E-net: moderate network overlap (3 shared associates: drehem×girsu: 3 shared) (+0.10)
- **urigalim** [drehem,girsu,umma] — 0.99 — E-net: strong network overlap (8 shared associates: girsu×drehem: 8 shared) (+0.15)
- **luningirsu** [drehem,girsu,umma] — 0.99 — E-net: moderate network overlap (3 shared associates: girsu×drehem: 3 shared) (+0.10)
- **urdumuzid** [drehem,girsu,umma] — 0.99 — E-net: weak network overlap (2 shared associates: girsu×drehem: 2 shared) (+0.05)

## Review Queue: 1398

| Category | Count |
|----------|-------|
| 2-archive, no date overlap | 863 |
| Rejected (deity conflict, era mismatch, junk) | 429 |
| Below threshold | 106 |

The 863 two-archive entries without date overlap are the highest-value review targets —
if date data becomes available, many could verify.

## Updated Totals

| Source | Cross-Archive Entities |
|--------|----------------------|
| Round 1 (Berkeley) | 755 |
| Round 2 (bootstrapped + evidence) | 51 |
| Round 3 (expanded + network) | 167 |
| **Combined total** | **973** |
| Review queue (not merged) | 1,398 |

## Are We Hitting the Floor?

**Yes, diminishing returns are clear:**
- R1 (Berkeley authority): 755 — the easy, high-quality matches
- R2 (bootstrapped variants): 51 — precision-first, evidence-verified
- R3 (expanded + network): 167 — but required significantly stricter evidence to maintain precision

The 167 new merges are real but the pool of findable matches is shrinking. The
remaining 1,398 review items are mostly:
1. Entities with no date data (can't verify without it)
2. Common-name patterns (need prosopographic review, not algorithmic matching)
3. Below-threshold name similarities

**Recommendation:** The algorithmic approach has found most of what's findable.
Further gains need either (a) human prosopographic review of the 863 two-archive
no-date-overlap entries, or (b) additional data sources (more complete date
assignments for Girsu/Umma entities).

## Limitations

1. **Network data is Drehem-centric.** Veldhuis's 552K rows cover 98% Drehem tablets.
   Girsu/Umma co-occurrence comes only from our transaction data (sparser).
2. **Date ranges depend on transaction dating.** Entities with undated transactions
   can't be placed → correctly demoted, not merged.
3. **Girsu's deep timeline** (pre-Ur III through post-Ur III) means era checking alone
   is insufficient — real range overlap is required (implemented).
4. **No title comparison.** Specific titles (šabra, sanga) would strengthen matches
   but aren't in Girsu/Umma entity tables.
5. **Confidence scores are ordinal, not probabilistic.** A 0.85 merge is "more confident
   than 0.75" but not "85% probability."

## Files

- Database: `sources/cross-archive-entities-round3.db`
  - `cross_archive_entities` (167 verified, `discovery_method='bootstrapped-r3'`)
  - `cross_archive_members` (member records)
  - `review_queue` (1398 flagged)
- This report: `sources/cross-archive-entities-round3.md`

All source databases and prior round outputs untouched (read-only throughout).
