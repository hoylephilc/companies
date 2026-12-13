# Contract billing, cost allowability and audit readiness

How technology spend is allocated so it supports contract billing, FAR cost allowability and audit. Nava's real programs, award ids and pricing types come from USAspending; all dollar amounts are SYNTHETIC (2026-11).

**Bottom line for 2026-11:** of $138,314 technology spend, **$27,508 is billable as ODCs on T&M orders** (CMS Blue Button and AB2D under GSA MAS). Another $30,271 sits on a billing hold until the state and VA joint-venture terms are confirmed, and $3,630 is in suspense because it is untagged.

## 1. Two views of the same dollars

The dashboard spreads shared costs (Datadog, Support, GitHub, Atlassian, developer AI tools) across projects so program leads see their full footprint. **Billing cannot do that.** Under FAR 31.202(a), a cost incurred for the same purpose in like circumstances must be treated consistently: if engineering tools are recovered through the overhead rate, they cannot also be charged directly to a T&M order. So the billing view keeps only direct cost.

| Project | Pricing | Management view | Direct cost | Reasonableness exclusion | Billable ODC |
|---|---|---|---|---|---|
| cms-ab2d | T&M | $21,225 | $12,272 | $0 | $12,272 |
| cms-bfd | T&M | $26,715 | $15,236 | $0 | $15,236 |
| cms-dmod | FFP | $16,949 | $7,891 | $0 | $0 |
| hhs-grants | FFP | $9,141 | $4,223 | $0 | $0 |
| il-ui-portal | Not public | $20,489 | $13,104 | -$1,458 | $0 |
| ma-pfml | Not public | $11,037 | $5,485 | $0 | $0 |
| va-claims-ai | Not public | $17,096 | $11,682 | -$4,086 | $0 |

## 2. Cost pools

| Pool | 2026-11 | Share |
|---|---|---|
| Direct - billable ODC (T&M) | $27,508 | 19.9% |
| Direct - absorbed in fixed price (FFP) | $12,114 | 8.8% |
| Direct - billing hold (terms to confirm) | $30,271 | 21.9% |
| IR&D (FAR 31.205-18) | $5,106 | 3.7% |
| Overhead pool (shared platform, tools, dev AI) | $56,932 | 41.2% |
| G&A pool | $2,753 | 2.0% |
| Suspense - unallocated (resolve before invoicing) | $3,630 | 2.6% |

Rules, in order (implemented in `scripts/05_governance_controls.py`):
1. Untagged or unattributed spend goes to **suspense** (GL 1950) and is cleared before any invoice.
2. Shared costs go to **overhead**, except corporate IT, which goes to **G&A**.
3. Nava Labs cloud and AI is **IR&D** (FAR 31.205-18). Grant-funded portions (Gates, Google.org) are credited out, not claimed.
4. Direct cost on a **T&M** order is a billable ODC. On **FFP** it is a direct job cost absorbed in the price: tracked for margin, EAC and future pricing, never invoiced. Where terms are not public (state contracts, VA through the Aquia Nava II JV), it is held until Contracts confirms.

## 3. FFP vs T&M

| | T&M / labor-hour order | FFP order |
|---|---|---|
| Cloud and AI ODCs | Reimbursed as "materials" at actual cost. FAR 16.601(a) lists *computer usage charges* among other direct costs; paid under FAR 52.232-7. | Included in the fixed price. Cost overruns reduce margin. |
| What FinOps owes Finance | Monthly ODC billing backup by order, account, service and resource (`tm_odc_billing_backup_2026-11.csv`). | Monthly direct job cost and an estimate at completion; early warning when cloud growth threatens margin. |
| Price basis | **EffectiveCost**: commitments amortized, credits applied. Never list price (that would be profit on materials) and never BilledCost alone (that ignores Savings Plan fees borne by the shared-services account). | Same basis, for margin reporting. |
| Waste | Excluded from billing (FAR 31.201-3 reasonableness). | Hits margin; reported in the EAC. |

## 4. GSA MAS order-level materials (OLM)

CMS Blue Button and AB2D are T&M orders under GSA MAS 47QTCA18D008M. Cloud resold under those orders is an OLM. GSAM 552.238-115 (formerly 552.238-82) governs OLM:
- OLM value may not exceed **33.33 %** of the order value (para (d)(4)). Annualized November-run-rate ODCs are under 1 % of each order's obligated value (`olm_cap_check.csv`), so the cap is not a constraint here.
- The contractor must get **three quotes** for each OLM above the simplified acquisition threshold (**$350,000** since Oct 1, 2025) unless it has an approved purchasing system. Annual AWS spend on each order is about $160K, but cumulative spend over the period of performance will cross the SAT. **Action:** confirm with Contracts how the original cloud vendor choice was competed or documented.
- OLM must be identified on the order and billed at cost. Travel is no longer an OLM.

## 5. Allowability matrix (summary)

Full matrix with evidence requirements: `allowability_matrix.csv`.

| Cost | Treatment | Reference |
|---|---|---|
| Client-dedicated cloud and AI usage | Direct ODC | FAR 31.202, 16.601(a), 52.232-7 |
| Savings Plans / reservations | Amortize to covered usage; unused commitment to overhead | FAR 31.201-4 |
| Credits and refunds | Credit the cost objective that bore the charge | FAR 31.201-5 |
| Shared platform, SaaS seats, developer AI tools | Overhead, allocated on a disclosed base | FAR 31.203 |
| Nava Labs | IR&D | FAR 31.205-18 |
| Idle or wasted resources | Exclude excess from billing | FAR 31.201-3 |
| Entertainment, vendor dinners | Unallowable, segregate in GL 7900 | FAR 31.205-14, 31.201-6 |
| Conference registrations | Overhead (training) | FAR 31.205-43 / -44 |
| Fines, late fees, interest | Unallowable | FAR 31.205-15, 31.205-20 |

## 6. Audit readiness checklist

- **Traceability:** every billed ODC dollar traces invoice -> usage line (CUR / export) -> tag or account map -> charge code -> GL -> client invoice. The billing backup file is the attachment.
- **Consistency:** written cost-treatment policy (this document) approved by the CFO; any change dated and applied prospectively.
- **Segregation:** unallowable costs in their own GL account, excluded from rate pools (FAR 31.201-6).
- **Allocation bases:** shared-cost bases (AWS spend share, Datadog usage, seats, headcount, on-call users) are documented and the source data retained.
- **Retention:** billing exports, invoices and allocation files kept for the FAR 4.703 retention period (generally three years after final payment).
- **Reconciliation evidence:** signed monthly three-way reconciliation with breaks and adjusting entries (`../reconciliation/`).
- **Reasonableness:** anomaly tickets and exclusions kept with the month's backup.
- **Questions to confirm on day 1:** Nava's disclosed accounting practices (is there a CAS disclosure statement?), indirect rate structure (overhead, G&A, fringe), whether any order has a dedicated ODC CLIN, and how the Aquia Nava II JV passes through cost.
