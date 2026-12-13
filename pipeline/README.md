# FinOps spend reporting prototype (synthetic data)

A working copy of the first FinOps Manager duty: dashboards and recurring reports on cloud, tool, token and platform spend, broken out by project, environment and team.

**Real programs, synthetic spend.** The programs, contract vehicles, award ids, pricing types (FFP vs T&M) and federal obligations are real public data from USAspending and Nava press releases (see `public_data/`). They are: CMS Blue Button 2.0, CMS AB2D, CMS DMOD 2.0, Simpler Grants.gov (HHS), VA disability benefits and AI work through the Aquia Nava II joint venture, the Illinois UI claimant portal, Massachusetts PFML and Nava Labs. All cloud, tool and token spend, accounts, budgets and volumes are synthetic, scaled to a ~700-person firm whose federal work is about 73% CMS. Unit prices approximate public list prices (AWS GovCloud, Azure Government, GCP, vendor price pages).

## What's here

| Folder | Contents |
|---|---|
| `raw/aws_cur2/` | AWS Data Exports, CUR 2.0 column schema, daily, GovCloud (us-gov-west-1). Includes Savings Plan covered usage, negation and recurring-fee lines, Business Support fee, a Bedrock promotional credit. |
| `raw/azure_cost_export/` | Azure Cost Management actual-cost export, EA schema 2024-08-01 (all 57 columns), Azure Government. Includes a SQL reservation purchase, an SLA refund, Azure OpenAI token meters, brace-less tag strings as Azure emits them. |
| `raw/gcp_billing_export/` | GCP standard usage cost export (BigQuery), flattened. Credits (promotion, sustained-use discount) in the `credits` JSON column, labels as key/value arrays. |
| `raw/saas_invoices/` | GitHub, Datadog, Atlassian and PagerDuty invoice lines, plus Datadog usage attribution by project tag. |
| `raw/ai_usage/` | Anthropic Console usage and cost export (cache read/write tokens), OpenAI organization costs export. |
| `public_data/` | Real USAspending and public company data on Nava (obligations by year and agency, awards, vehicles, teaming). |
| `reference/` | Projects with contract vehicle, award id, pricing type and billability; cost treatment (direct ODC vs indirect), teams and headcount, account-to-owner map, tag normalization dictionary, naming rules, budgets, business volume metrics. |
| `curated/` | `focus_unified_direct.csv` (FOCUS 1.2 columns, direct allocation), `focus_unified_allocated.csv` (shared costs spread), `anomalies.csv`, `monthly_summary_by_project.csv`, `optimization_tracker.csv` (15 savings items with engineering, realized vs estimated), `savings_realized_monthly.csv`, `forecast_backtest.csv`, `finops_scorecard_monthly.csv` (unit costs, savings, forecast accuracy, tagging, commitments). |
| `reports/` | `monthly_spend_report_2026-11.md` (month-end report with variance commentary) and `finops_spend_workbook.xlsx` (budget vs actual, pivots, FOCUS monthly data). |
| `decks/monthly_spend_review/` | Slides files for the monthly spend review (Finance leadership pack plus CMS client appendix), built by script 06. Live deck: https://claude.ai/artifact/1AKrqJ6iCg7r9CCZQA4FE9 |
| `dashboard/` | `finops_dashboard.html` opens offline in any browser; `dashboard_data.json` is what it reads. |
| `scripts/` | The pipeline. |

## Run it

```
python3 scripts/01_generate_mock_exports.py .   # native-format exports + reference data
python3 scripts/02_normalize_allocate.py .      # FOCUS normalization, allocation, anomaly detection
python3 scripts/03_build_reports.py . 2026-11   # dashboard + monthly report
python3 scripts/05_optimization_scorecard.py .  # savings tracker, scorecard, forecast backtest (run before 03)
python3 scripts/04_export_workbook.py .         # Excel workbook for finance
python3 scripts/06_build_review_deck.py         # monthly review deck files
```

Or run everything in order with `bash scripts/run_all.sh`. `dashboard/links.json` lists related pages shown on the dashboard.

To use real data, drop the real exports into `raw/` in the same formats, replace the reference files, and skip step 1.

## Built-in messiness (what a real day-1 dataset looks like)

- Tag drift: `Staging`/`stage`/`stg`, `CMS-MPF`/`cms_mpf`, `user_Project` vs `user_project`, Azure `"Project": "MA PFML"`.
- Untaggable spend: on-demand Bedrock calls carry no resource tags; orphaned EBS volumes and snapshots.
- Anomalies: Bedrock reprocessing loop (Oct 14-17), untagged GPU instance left on in VA dev (from Nov 6), debug logging in IL dev (from Nov 18), and a planned Medicare Open Enrollment scale-up that is labelled expected.
- Commitments: AWS Compute Savings Plan (amortized with the standard CUR formula) and an Azure SQL reservation (12-month amortization).
- Credits: AWS promotional credit, GCP promotion and sustained-use discounts, Azure SLA refund.

## Key definitions

- **Cloud**: IaaS/PaaS on AWS, Azure, GCP. **Token**: AI model usage on any provider. **Tool**: per-seat SaaS. **Platform**: shared platform services (AWS shared-services account, AWS Support, Datadog).
- **EffectiveCost** is amortized (commitments spread, credits applied). **BilledCost** is the invoice/cash view.
- **Billability**: T&M orders can bill cloud and tools as other direct costs; FFP orders absorb them (overruns hit margin); state contracts are "to confirm" because pricing is not public.
- **Allocation order**: tag, normalized tag, naming rule, account default, otherwise Unallocated. Shared costs are spread by AWS spend, Datadog usage attribution, engineering seats, headcount or on-call users.

## Questions to confirm on day 1

1. Which client environments are contractor-paid ODC pass-through vs government-furnished accounts (where Nava never sees the bill)?
2. Is there an AWS Organizations payer and Azure EA/MCA billing account we can export from, and are FOCUS exports already enabled?
3. Is there a tagging policy, and who owns enforcement (SCPs, Azure Policy)?
4. How does finance treat tools and AI spend: direct ODC, overhead, G&A or IR&D?
5. What CLIN or budget figures should spend be measured against, and how often?
