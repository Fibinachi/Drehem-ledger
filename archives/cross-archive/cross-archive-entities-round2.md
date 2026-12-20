# Cross-Archive Entity Resolution — Round 2 (Bootstrapped)

**Date:** 2026-10-10
**Method:** Bootstrapped normalization from round 1 variants + evidence verification
**Output DB:** `sources/cross-archive-entities-round2.db` (read-only on all inputs)
**Directive:** Precision over recall (Charles). Duplicate accounts acceptable; false merges are not.

## Summary

Round 1 found 755 cross-archive entities using Berkeley's name authority, but Berkeley
is Drehem-centric — only 10.8% of Girsu and 13.8% of Umma entities matched. Round 2
uses round 1's own spelling variants to bootstrap a secondary normalizer, then requires
**corroborating evidence** (not just name match) for every merge.

**New evidence-verified merges: 51** (225 member records, avg confidence 0.802)

**Updated total: 806 cross-archive entities** (755 round 1 + 51 round 2, zero overlap)

**Review queue: 4,072 groups** flagged for human review (not merged)

## Method

### 1. Bootstrapped Normalizer
Built a Sumerian-aware comparison key (lowercase, strip determinatives, normalize
š/ŋ, strip sign indices, collapse double consonants, strip morphological endings).
Calibrated against round 1's 755 groupings as ground truth: **87.5% of groups fully
agree, 92.3% of members agree** with the normalizer's majority key.

### 2. Applied to Unmatched Entities Only
- Drehem unmatched: 3,685 | Girsu unmatched: 9,002 | Umma unmatched: 6,682
- Grouped by comparison key across archives → 2,314 candidate cross-archive groups

### 3. Precision-First Scoring (Initial)
- Base 0.35 for bootstrapped key match (vs 0.50 for Berkeley in round 1)
- Etype compatibility REQUIRED (+0.20); conflicts capped at 0.40
- 3-archive presence +0.15; distinctive key +0.10; short key -0.25; common name -0.20
- Merge threshold: 0.70 → **135 initial merges**

### 4. Common-Name Demotion
21 merges demoted: names matching high-risk patterns (dumu-, lu-dingir, dingir-mu,
lugal-, szesz-, ur-) that likely conflate distinct individuals. Moved to review.

### 5. Evidence Verification (Charles's requirement)
**Name match alone is not enough.** Each of the remaining 114 merges was checked for:
- **E-date:** Date-range overlap computed from transactions (Girsu/Umma) or
  first_year/last_year (Drehem). Converted to ordinal timeline.
- **E-role:** Role consistency — does the entity serve the same function
  (official vs non-official) across archives?

Scoring with evidence:
- Date overlap confirmed: +0.20 | No overlap: -0.15 | Unknown: +0.00
- Role consistent: +0.10 | Inconsistent: -0.10 | Unknown: +0.00
- Merge requires ≥ 0.70 **with** evidence

**Result: 51 verified, 63 demoted** (mostly "insufficient date data" — Girsu/Umma
entities with no dated transactions; correctly flagged, not merged).

### 6. Critical Catch
One demoted merge (`geszkinti`) had a **pre-Ur III vs Ur III era mismatch** —
the Girsu entity was from Gudea's era (~2140 BCE), the Drehem entity from
Amar-Suen (~2040 BCE). A century apart. Without date checking, this would have
been a false merge. This validates the evidence-first approach.

### 7. Fuzzy Matching (Review Only)
1,809 near-miss pairs (edit distance ≤ 2, distinctive names only) added to review
queue. **Fuzzy matches are never auto-merged** — they are candidates for human review.

## Verified Merges: Top 20

All span 3 archives. Each has documented date overlap and role consistency.

| Key | Confidence | Evidence |
|-----|-----------|----------|
| szaraabdu | 0.85 | 1-yr overlap; consistent non-official |
| szesagku | 0.85 | 5-yr overlap; consistent non-official |
| szunumun | 0.85 | 13-yr overlap; consistent non-official |
| abairi | 0.85 | 2-yr overlap; consistent non-official |
| aszgar | 0.85 | 5-yr overlap; consistent non-official |
| baagar | 0.85 | 8-yr overlap; consistent non-official |
| bahung | 0.85 | 1-yr overlap; consistent non-official |
| bargal | 0.85 | 12-yr overlap; consistent non-official |
| barsug | 0.85 | 7-yr overlap; consistent non-official |
| geszdu | 0.85 | 4-yr overlap; consistent non-official |
| gugesz | 0.85 | 6-yr overlap; consistent non-official |
| hursag | 0.85 | 16-yr overlap; consistent non-official |
| kiszib | 0.85 | date overlap; consistent non-official |
| kubabar | 0.85 | date overlap; consistent non-official |
| lagiip | 0.85 | date overlap; consistent non-official |
| luebgal | 0.85 | date overlap; consistent non-official |
| maszgal | 0.85 | date overlap; consistent non-official |
| maszkan | 0.85 | date overlap; consistent non-official |
| muszen | 0.85 | date overlap; consistent non-official |
| nigbab | 0.85 | date overlap; consistent non-official |

Full evidence per merge is in the `evidence` column of `cross_archive_entities`.

## Review Queue Breakdown (4,072 total)

| Category | Count | Action |
|----------|-------|--------|
| Below threshold (name match only) | 2,158 | Human review |
| Demoted: common name pattern | 21 | Prosopographic review |
| Demoted: insufficient evidence | 84 | Review if dates become available |
| Fuzzy candidates (edit dist ≤ 2) | 1,809 | Human review |

The review queue is in the `review_queue` table, ranked by confidence. High-value
targets: 2-archive groups with 4+ members, and 461 three-archive groups that fell
just below threshold.

## False Positive Risk Assessment

**Verified merges (51): LOW risk.**
- Every merge has 3-archive presence + date overlap + role consistency
- Average confidence 0.802
- Common-name patterns excluded
- Zero overlap with round 1 (no double-counting)

**Residual risks:**
- Short overlap windows (1-2 years) could still be coincidental for common names
- Role data is coarse (official vs non-official only)
- No title-level comparison (šabra, sanga, etc. not available for Girsu/Umma)
- 51 is conservative — real cross-archive count is higher, but these are the ones
  we can defend

**Review queue (4,072): NOT merged.** These are flagged, not asserted. The queue
is a worklist, not a result.

## Updated Totals

| Source | Cross-Archive Entities |
|--------|----------------------|
| Round 1 (Berkeley) | 755 |
| Round 2 (bootstrapped + evidence) | 51 |
| **Combined total** | **806** |
| Review queue (not merged) | 4,072 |

## Limitations

1. **Normalizer agreement 92.3%, not 100%.** The bootstrapped key is good but not
   perfect. Some valid matches are missed; a few questionable ones may have slipped
   through (mitigated by evidence requirements).
2. **Date data gaps.** Many Girsu/Umma entities lack dated transactions → couldn't
   verify → correctly demoted to review, not merged.
3. **Girsu's deep timeline.** Girsu spans pre-Ur III (Gudea, Urukagina) through Ur III.
   Era mismatches are caught by date checking, but entities with no dates can't be placed.
4. **No title comparison.** An official's specific title would strengthen/weaken matches
   but isn't in Girsu/Umma entity tables.
5. **Fuzzy matches are noisy.** 1,809 candidates is a large review burden. Prioritize
   by distinctive names and 3-archive presence.

## Files

- Database: `sources/cross-archive-entities-round2.db`
  - `cross_archive_entities` (51 verified merges, with `evidence` and `discovery_method='bootstrapped'`)
  - `cross_archive_members` (225 member records)
  - `review_queue` (4,072 flagged groups)
- This report: `sources/cross-archive-entities-round2.md`

All source databases and round 1 outputs untouched (read-only throughout).
