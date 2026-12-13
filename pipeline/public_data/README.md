# Nava PBC: public financial and contract data

Compiled 2026-12-12. This is **real public data**, unlike the synthetic data in the rest of `finops/`. Every row names its source and link.

**Source of record for federal contracts: the USAspending API** (`api.usaspending.gov`, pulled 2026-12-12), queried by UEI **E9T7F9N2ERR4** (Nava PBC) and **WFCXH3WKD4K7** (Aquia Nava II LLC, the VA joint venture). An earlier version built from public mirrors (HigherGov, AwardAtlas, GovCon in a Box) is kept in `mirror_snapshot_2026-12-12/`. Where the two differ, `nava_usaspending_reconciliation.csv` lists each difference and each CSV has a mirror-value column.

**SAM.gov was not checked.** `api.sam.gov` is reachable but requires an API key, and none was available. CAGE code, SAM registration dates and NAICS list still come from HigherGov via the mirrors.

## Headline numbers (USAspending)

- **$362.4M obligated to Nava as prime**, 23 contract awards, 299 transactions, FY2016 to FY2027 to date. No federal grants or loans.
- **By fiscal year:** FY2019 $21.8M, FY2020 $35.0M, FY2021 $28.8M, FY2022 $29.7M, FY2023 $48.3M, FY2024 $74.1M, **FY2025 $86.7M**, **FY2026 $28.0M** (down 68%), FY2027 to Dec 12 $1.9M.
- **Client mix (awarding agency):** HHS 84.2% ($305.0M; CMS alone $264.4M, 73.0%), GSA 7.0%, SEC 4.2%, OPM 2.2%, DOL 1.3%, DOJ 1.1%. By *funding* agency HHS is 89.5%, because GSA's CDC ReportStream orders are HHS money.
- **Vehicle concentration:** $354.1M of the $362.4M (98%) ran through Nava's GSA MAS 47QTCA18D008M, either as direct orders or as calls under BPAs set up on it.
- **Joint venture:** Aquia Nava II holds VA SPRUCE orders worth $29.4M obligated (VA disability-benefits crew $24.0M; VA National AI task $5.4M).
- **Subcontracting:** Nava reported $33.1M of subawards under its primes (Focus Consulting $10.9M, ICF $4.1M, Verdance $3.0M, Aquia $2.8M, Peraton $2.7M). Nava itself was a sub on 4 primes, the largest being TISTA's VA Caseflow ($12.0M, 2021).

Obligations are money agencies commit, often for a year of work at a time, so they are lumpy and are not revenue. The FY2026 drop is real in the data but partly timing: several CMS orders were funded in FY2025, and the HQR order (75FCMC25FJ061) ended in March 2026 after only $370.5K was obligated.

## Main differences from the mirror figures

| Item | Mirror | USAspending |
|---|---|---|
| Total prime obligations | $320.3M (21 awards) | **$362.4M (23 awards)**: mirror missed 2016-2021 DUNS-era CMS awards |
| Obligations by fiscal year | not available | FY2024 $74.1M, FY2025 $86.7M, FY2026 $28.0M |
| HHS share | 84.6% or ~65% | 84.2% awarding, 89.5% funding; the 65% figure is not supported |
| HQR order 75FCMC25FJ061 | $19.21M obligated | **$370.5K** obligated; $19.21M was the exercised value |
| DMOD 2.0 (75FCMC23F0001) | $24.3M | $33.2M |
| Aquia Nava II VA task | $42.75M | $24.0M obligated ($40.7M potential) |
| "OPM Digital Services BPA" | OPM vehicle | GSA-awarded (EO 14240), OPM-funded BPA 47QACA26A0052 |
| HQ address | 1 Thomas Cir NW | 601 13th St NW, Fl 12 (check SAM.gov) |
| Missing descriptions | 3 large CMS orders | Cloud IT Ops ($80.3M), AB2D/claims data APIs ($39.7M), Blue Button 2.0 ($19.6M) |
| Nava as sub | HigherGov FSRS records | Different set of records; both kept and labelled |

Full list: `nava_usaspending_reconciliation.csv`.

## Files

| File | Contents | Source |
|---|---|---|
| `nava_federal_obligations_by_fiscal_year.csv` | **New.** Obligations by FY and agency, with CMS and transaction counts | USAspending |
| `nava_federal_obligations_by_agency.csv` | All-time obligations by awarding agency, with mirror comparison | USAspending |
| `nava_federal_prime_awards.csv` | All 23 prime contract awards: vehicle, funding agency, obligated, outlays, current and potential value, dates, competition, subaward totals, mirror value | USAspending |
| `nava_contract_vehicles.csv` | 12 IDVs/BPAs/BOAs with ceilings and obligations through each, plus CTAs and state vehicles from the mirror | USAspending; mirror for non-federal rows |
| `nava_subawards_and_teaming.csv` | Nava as sub, Aquia Nava II JV orders, every subaward under Nava's primes, plus mirror-only teaming rows | USAspending; mirror rows labelled |
| `nava_usaspending_reconciliation.csv` | **New.** Each mirror-vs-USAspending difference and what explains it | Both |
| `nava_entity_profile.csv` | UEI, CAGE, address, NAICS, leadership; new `usaspending_check` column | SAM via mirrors; USAspending checks |
| `nava_company_facts.csv` | Headcount, funding, grants, M&A, revenue estimate | Nava, Revelio, CB Insights, USAspending |
| `nava_state_and_other_clients.csv` | State clients and philanthropic grants (unchanged; USAspending does not cover state contracts) | Nava press, HigherGov |
| `usaspending_raw/` | Raw API responses and the two scripts that pulled them, for re-running | USAspending |
| `mirror_snapshot_2026-12-12/` | The earlier mirror-based CSVs and README, unchanged | Mirrors |

## Still open

- **SAM.gov:** a free API key from sam.gov (Account Details > API Key) would confirm CAGE, registration dates, the current address and the full NAICS list.
- **Revenue:** still not public. The estimate in `nava_company_facts.csv` (~$120M to $170M) is a sizing number. Federal prime obligations of $74M to $87M in FY2024-25 are consistent with it once state and subcontract work is added.
- **State contract values** (Illinois IDES, Massachusetts PFML, Minnesota) are not in USAspending. The Illinois Comptroller contract database is the next place to look.
- **Data lag:** USAspending civilian contract data is usually current within days, but subaward (FSRS) reports can lag by months.
