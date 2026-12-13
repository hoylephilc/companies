# Nava PBC: public financial and contract data

Compiled 2026-12-12 from public sources. Every row in the CSVs names its source, link and a confidence rating. This is **real public data**, unlike the synthetic data in the rest of `finops/`.

## Does Nava publish financials?

No. Nava PBC is privately held and files no public financial statements. Its annual Public Benefit Reports (2018 to 2025) describe mission and impact, not revenue or profit. What you can piece together:

- **Federal contract data (USAspending / FPDS):** about **$310M to $320M obligated to Nava as prime since 2022** (234 transactions per GovCon in a Box; $320.3M across 21 award records per AwardAtlas). About **$354M has run through its GSA Schedule** since 2018. That is roughly **$70M to $90M a year in federal prime obligations**, which is cash committed by agencies, not recognized revenue.
- **Headcount:** about **700 employees** (Nava, Feb 2026: "nearly 700"; Revelio Labs, Q2 2026: 704, up 18.5% year over year). Roughly 50% engineering.
- **Funding:** no venture equity found. A $2.09M PPP loan in 2020 (forgiven), two Gates Foundation grants totalling $5.6M (2023, 2024) and a $1.5M Google.org grant (2025) for Nava Labs AI work. Acquired Beam (cash-assistance payments platform) in Feb 2026, terms undisclosed.
- **Revenue estimate (mine, low confidence):** about **$120M to $170M a year**, from ~650 to 700 staff at $180K to $240K revenue per employee, typical for government IT services. Treat it as a sizing number, not a fact.

## Client mix

| Client group | What the data shows |
|---|---|
| **CMS / HHS** | The anchor client. 85% of federal prime obligations in the AwardAtlas view ($271M), about 65% per HigherGov. Medicare modernization, Care Compare, claims data APIs, Hospital Quality Reporting, benefits verification, plus HHS Simpler Grants.gov ($100M SWIFT BPA). |
| **Other federal (prime)** | GSA ($23M), SEC ($9.5M), OPM ($7.9M), DOL ($4.7M), DOJ ($4.0M). |
| **VA** | Mostly *not* as prime. Nava's VA work runs through the Aquia Nava II JV ($42.8M VA disability-form task on SPRUCE) and as a subcontractor. |
| **States** | Paid leave primes in Massachusetts, Maryland ($15.6M) and Minnesota; UI in Illinois (2026), New Jersey and California; integrated benefits in Vermont and Nebraska; Montana WIC. State award values are mostly not published. |
| **Teaming** | Mentor to Focus Consulting (8(a)), Aquia (SDVOSB) and Verdance; these are also its largest subcontractors. Teams with Corbalt on CMS platform operations ($43M SPOC CTA, MPSM). |

## Main contract vehicles

GSA MAS 47QTCA18D008M (through 2028) carries most federal work. CMS BPA ($1.0B ceiling, to 2029), HHS SWIFT BPA ($100M), SEC and OPM digital services BPAs, NASA SEWP VI (new, Nov 2026), VA SPRUCE via the JV. State vehicles: Massachusetts ITS81, New York OGS, Pennsylvania DGS.

## Gaps

- **Obligations by fiscal year** were not available from the mirrors. The USAspending API (`api.usaspending.gov`) and SAM.gov API are blocked by this project's network settings. Allowing them would give exact FY totals, every transaction and FSRS subaward records.
- The largest CMS orders (75FCMC19F0104, 75FCMC23F0009, 75FCMC24F0041) have amounts but no descriptions in the sources reached.
- State contract values for Illinois IDES, Massachusetts PFML and Minnesota were not found. The Illinois Comptroller contract database is the next place to look.
- Some HigherGov figures differ from AwardAtlas because they were captured on different dates; both are kept with their source.

## Files

| File | Contents |
|---|---|
| `nava_entity_profile.csv` | UEI, CAGE, SAM registration, NAICS, leadership |
| `nava_company_facts.csv` | Headcount over time, funding, grants, M&A, revenue estimate |
| `nava_federal_prime_awards.csv` | 17 largest prime awards with vehicle, values, dates |
| `nava_federal_obligations_by_agency.csv` | Obligations by agency |
| `nava_contract_vehicles.csv` | Federal and state vehicles, ceilings, terms |
| `nava_subawards_and_teaming.csv` | Nava as sub or JV member, and Nava's own subs |
| `nava_state_and_other_clients.csv` | State clients and philanthropic grants |
