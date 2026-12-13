# FinOps governance, controls and billing (synthetic data)

The "Governance, Controls, and Billing" duties of the FinOps Manager role, built on the same dataset as the dashboard. Real Nava programs, award ids, contract vehicles and pricing types (USAspending); synthetic spend, budgets, invoices, general ledger, incidents and people.

**Shareable page:** https://claude.ai/artifact/QGvCbCz6V2UNs5MVgdFFrM (source `page/governance.html`).

| Folder | What it covers |
|---|---|
| `iac/aws/` | Terraform: per-project AWS Budgets (ACTUAL 50/80/100/120 %, FORECAST 100 %), untagged-spend budget, Cost Anomaly Detection monitors and subscriptions ($100 and 40 %), non-prod budget action that applies a freeze SCP. `policies/`: tag policy, cost-guardrail SCP, freeze SCP. `cloudformation/`: anomaly detection alternative. |
| `iac/azure/` | Terraform for Azure Government subscription budgets and action group; Azure Policy (required tags, inherit tags, allowed VM sizes, Log Analytics daily cap). |
| `iac/gcp/` | Terraform for GCP budgets with Pub/Sub for the Nava Labs projects. |
| `controls/` | Budget status and full alert log by month (from the FOCUS data), anomaly-detection backtest (time to detect with and without the monitors). |
| `runbooks/` | Anomaly investigation runbook with severities, steps, SQL and write-up template. |
| `incidents/` | Worked incident: idle GPU instance in shared non-prod (Nov 6-30, $4,086 excess). |
| `process/` | Cost-governance process (approval tiers, guardrails, cadence, scorecard), RACI, approved service catalog. |
| `billing/` | Contract billing and FAR allowability guide (FFP vs T&M, ODCs, GSA MAS order-level materials, audit checklist), allowability matrix, cost pools, management vs billing view, T&M ODC billing backup, reasonableness exclusions, OLM cap check. |
| `reconciliation/` | Synthetic vendor invoices and general ledger, three-way reconciliation, eight planted breaks with root cause and fix, adjusting journal entries, procedure. |
| `governance_workbook.xlsx` | Everything above in one workbook for Finance and Accounting. |
| `scripts/` | `05_governance_controls.py` builds controls, billing, reconciliation and the workbook from `curated/`; `06_build_page.py` builds the page from `page_template.html`. |

## Rebuild
```
cd finops
python3 governance/scripts/05_governance_controls.py . 2026-11
python3 governance/scripts/06_build_page.py .
```
The Markdown write-ups in `billing/` and `reconciliation/` quote figures from the Dec 12, 2026 run; re-check them if `curated/` is regenerated.

## Caveats
- Terraform is format-checked, not planned against live accounts. Account ids, emails, amounts and built-in Azure policy ids should be verified before use.
- GovCloud usage is billed through the linked commercial account, so AWS Budgets and anomaly monitors are deployed there.
- FAR and GSAM references are a practitioner's reading, not legal advice. Thresholds: SAT $350,000 and micro-purchase $15,000 since Oct 1, 2025 (FAC 2025-06); OLM clause now GSAM 552.238-115.
