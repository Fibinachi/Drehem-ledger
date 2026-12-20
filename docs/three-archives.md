# Three Archives: Drehem, Umma, Girsu

**Date:** 2026-10-10
**Status:** Research in progress. Not yet peer-reviewed.

## What we did

We expanded from the Drehem livestock archive to two additional Ur III administrative archives — Umma and Girsu — parsed them with the same pipeline, and ran cross-archive entity resolution to identify officials appearing in multiple archives.

This gives us three complementary views of the Ur III state's economy, not three views of the same transactions.

## The three archives

| Archive | Tablets | Entities | Transactions | Primary commodities |
|---------|---------|----------|--------------|---------------------|
| Drehem (Puzriš-Dagan) | 15,745 | 4,227 | 59,574 | Livestock (sheep, goats, cattle) |
| Umma | 30,411 | 7,142 | 53,580 | Grain, land (GAN2), labor-days |
| Girsu (Lagaš) | 25,094 | 8,633 | 55,506 | Mixed; deeper chronology |

**Total: ~71,000 tablets, ~168,000 transactions.**

Drehem was the state's livestock clearinghouse. Umma was a grain-producing province. Girsu was a long-standing regional administration whose archive predates the Ur III empire (kings Lugalanda, Urukagina, Gudea appear alongside Ur III rulers).

## Cross-archive entity resolution

**973 entities** identified as appearing in two or more archives, across three rounds of increasingly strict matching.

| Round | New merges | Cumulative | Method |
|-------|-----------|------------|--------|
| 1 | 755 | 755 | Berkeley name authority + confidence scoring |
| 2 | 51 | 806 | Evidence-filtered (date ranges, titles, transaction patterns) |
| 3 | 167 | 973 | Shared-associate network corroboration |

**Matching principle:** precision over recall. A matching name alone is never enough. Each merge required corroborating evidence — compatible date ranges, consistent entity types, matching titles/roles, or shared network associates.

**Unresolved:** 1,398 candidates left unmerged for Assyriological review. These are packaged as a contribution for specialists, not decided computationally.

### Top cross-archive officials

| Official | Total attestations | Drehem role | Provincial presence |
|----------|-------------------|-------------|---------------------|
| Abbasaga | 9,198 | Senior disbursement (129K animals out) | 12 txns (trivial) |
| Nalu | 4,336 | Disbursement | 2 txns |
| Nasag | 4,185 | Disbursement | 1 txn |
| Ludiŋirak | 2,973 | Disbursement (livestock) | Land transactions in Umma/Girsu |
| UrKugnunak | 2,902 | Disbursement | 2 txns |

The highest-attestation officials are Drehem disbursement specialists. Their provincial appearances are minimal — they are capital administrators who occasionally appear in provincial paperwork, not provincial officials visiting the capital.

### 17 bridge officials

17 officials show a clean commodity split: **livestock in Drehem, agrarian goods (grain, land, labor) in the provinces.** These are generalist administrators with authority across resource types and geographic zones — the connective tissue of the empire.

The clearest case is Ludiŋirak: disburses sheep and goats in Drehem (1,702 transactions), but transacts in land in Umma (259,202 GAN2 units) and Girsu.

## Key finding: integration through personnel, not goods

The single most telling statistic:

| Archive | Transactions involving cross-archive officials |
|---------|-----------------------------------------------|
| Drehem | 52.6% |
| Girsu | 4.1% |
| Umma | 4.1% |

Over half of Drehem's transactions involve officials who also appear in provincial archives. But in Umma and Girsu, those same officials touch only 4% of transactions.

**The archives do not record inter-archive shipments.** No tablet says "shipped 50 sheep from Drehem to Umma." Each archive documents its own local transactions. What connects them is **shared personnel** — the same bureaucrats operating in multiple administrative contexts.

This means:

1. **We cannot consolidate the three archives into a single double-entry ledger.** Each is a standalone set of books. Without documented inter-archive transfers, there is no way to reconcile them as one accounting system.

2. **The Ur III "empire" was politically integrated but not economically unified.** Drehem collected livestock locally and disbursed centrally. Umma collected grain and managed labor locally. The provinces were largely self-contained economies (96% of their transactions involve purely local officials).

3. **The integration mechanism was people, not paperwork.** The same elite circulated through separate local economies. This supports the redistribution model (Polanyi) over a market-trade model: the state allocated resources through administrative command, not commercial exchange.

4. **There is no "trade network" in the transaction data.** Transaction types are disbursement, receipt, and transfer — no debt, no credit, no commercial instruments. This is tribute and allocation, not commerce.

## Temporal pattern

Cross-archive activity peaks under **Amar-Suen** across all three archives, then declines under Šū-Suen and collapses under Ibbi-Suen. The integrated bureaucracy was a high-water mark, not a permanent condition. This tracks the empire's political disintegration.

## Limitations

- **No double-entry consolidation possible.** See above.
- **Berkeley name authority is Drehem-centric.** Only ~11-14% of Girsu/Umma entities matched vs 26% for Drehem. The 973 cross-archive entities are a floor, not a ceiling.
- **No date-range validation for provincial entities.** Girsu/Umma entity tables lack first/last year fields. Temporal overlap was not systematically checked.
- **Common names inflate matches.** Names like Dada, Abba, Urtur are common; some matches may be distinct individuals.
- **80 ambiguous cases** (conflicting entity types across archives) flagged for human review.
- **Commodity units aren't comparable** across archives. GAN2 (land area) quantities are orders of magnitude larger than livestock head counts.

## Files

| Path | Contents |
|------|----------|
| `archives/umma/umma-ledger.db` | Umma parsed database (30,411 tablets, 53,580 transactions) |
| `archives/girsu/girsu-ledger.db` | Girsu parsed database (25,094 tablets, 55,506 transactions) |
| `archives/cross-archive/cross-archive-entities.db` | Round 1 entity matches (755) |
| `archives/cross-archive/cross-archive-entities-round2.db` | Round 2 entity matches (51) |
| `archives/cross-archive/cross-archive-entities-round3.db` | Round 3 entity matches (167) |
| `archives/cross-archive/cross-archive-financial-analysis.md` | Full financial analysis report |

## Method note

All source databases were accessed read-only. Entity resolution used Veldhuis's Berkeley name authority (`Ur_03_PD_PNs.atf` from niekveldhuis/Sumerian-network), validated at 99.1% against Drehem's existing normalized forms. Confidence scoring combined name match, entity-type compatibility, multi-archive presence, and attestation volume. Rounds 2 and 3 added date-range checks, title/role matching, transaction-pattern analysis, and shared-associate network corroboration.

Charles's design principle throughout: **"Rather have duplicate accounts than a false merge."**
