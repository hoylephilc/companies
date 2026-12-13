# Cost-governance process

How new services get approved, which guardrails stop costly mistakes, and who is responsible. Spend figures and thresholds are SYNTHETIC; program names and contract types are real public data.

**Principle:** governance should never slow delivery. Most requests are pre-approved through the service catalog. Review effort grows with dollars at risk and with contract exposure, not with how new the technology sounds.

## 1. New-service approval workflow

```
Request (intake form, 5 min) -> Auto-check -> Tier 1/2/3 review -> Provision with tags + budget -> 30-day check-in
```

**Intake form fields:** service and provider; project and charge code; environment; expected monthly cost and the driver behind it (users, requests, GB, tokens); contract vehicle and pricing type (pulled from `reference/projects.csv`); does it touch client data or need an ATO change; owner and end date; exit plan.

**Auto-check (FinOps, same day):** service in `approved_service_catalog.csv`? Charge code valid and open? Contract allows ODCs of this kind? Order-level-materials headroom on GSA MAS T&M orders? Vendor already on the vendor list?

| Tier | When | Approver | Target turnaround |
|---|---|---|---|
| 1 | Catalog service, < $1K/month, existing vendor | Engineering lead (FinOps informed) | Same day |
| 2 | $1K to $10K/month, restricted catalog item (GPU, Bedrock, Azure OpenAI, new AI API keys), or new SaaS vendor | FinOps manager, with Security and Contracts consulted | 2 business days |
| 3 | > $10K/month, any commitment purchase (Savings Plan, reservation, prepaid tokens), AI processing client data, new ODC line on a contract | CFO (or delegate), after Contracts confirms allowability and billing | 5 business days |

**Outputs of approval:** a budget in Terraform, tags and charge code assigned, an entry in the service catalog if new, a forecast line, and a calendar check-in at 30 days to compare actual with the estimate (feeds forecast-accuracy tracking).

## 2. Provisioning guardrails

| Guardrail | Where | Mode | Stops |
|---|---|---|---|
| Required tags `project`, `env`, `team` (+ `charge-code` on client accounts) | AWS tag policy + SCP; Azure Policy deny + inherit from resource group | Preventive | Unattributable spend (Nov: $3.6K unallocated) |
| Allowed regions (us-gov-west-1, us-gov-east-1) | SCP | Preventive | Shadow environments, data-residency breaches |
| GPU and very large instances only for approved principals; none in dev/staging | SCP; Azure allowed VM SKUs | Preventive | Idle GPU (Nov incident, $4.1K) |
| Approved foundation models only | SCP on Bedrock invoke actions | Preventive | Unbudgeted model use, unreviewed models |
| Commitment purchases only by the FinOps role | SCP | Preventive | Uncoordinated Savings Plans / reservations |
| Daily ingestion cap on non-prod Log Analytics | Azure Policy deny | Preventive | Debug logging blow-ups (Nov incident, $1.5K) |
| Budgets per project, ACTUAL 50/80/100/120 % + FORECAST 100 % | AWS Budgets, Azure budgets, GCP budgets, FOCUS detector for SaaS/AI | Detective | Overruns, found weeks early |
| Anomaly monitors (service, account, project tag) at >= $100 and >= 40 % | AWS Cost Anomaly Detection; FOCUS detector | Detective | Spikes, found next day |
| Non-prod freeze at 120 % (manual approval) | AWS Budget action -> SCP | Corrective | Runaway non-prod |
| Expiry tag + nightly stop of expired dev resources | Lambda / Automation | Corrective | Forgotten experiments |
| AI API keys: one workspace per project with spend limits; no personal keys | Anthropic / OpenAI org settings | Preventive | Untraceable token spend |

**Exceptions:** time-boxed (max 30 days), requested in the same intake form, approved by the platform lead with FinOps consulted, and listed in the monthly review until closed.

## 3. RACI

R = responsible, A = accountable, C = consulted, I = informed. Full table in `raci.csv`.

| Activity | FinOps | Eng lead | Program/PM | Finance & Acctg | Contracts | Security/Platform | CFO |
|---|---|---|---|---|---|---|---|
| Tagging and account standards | A/R | C | I | C | I | R | I |
| Guardrails (tag policy, SCPs, Azure Policy) | A | I | I | I | I | R | I |
| Set project budgets | R | C | A | C | C | I | I |
| Configure budgets, alerts, anomaly monitors | A/R | I | I | I | I | C | I |
| Triage anomaly alerts (first 24 h) | A | R | I | I | I | C | I |
| Resolve anomaly | C | A/R | I | I | I | C | I |
| Approve new service, tier 1 | R | A | I | I | I | C | I |
| Approve new service, tier 2 | A/R | C | C | C | C | C | I |
| Approve new service, tier 3 | R | C | C | C | C | C | A |
| Cost-allowability determination | C | I | I | A/R | C | I | I |
| Bill ODCs on T&M invoices | R | I | C | A | C | I | I |
| Invoice-usage-GL reconciliation | R | I | I | A | I | I | I |
| Monthly spend review | A/R | C | R | C | I | I | I |
| Guardrail exceptions | R | R | C | I | I | A | I |
| Annual policy review | R | C | C | C | C | C | A |

## 4. Operating cadence

| Cadence | Activity |
|---|---|
| Daily | Anomaly digest; Sev 1/2 triage |
| Weekly | Idle and untagged resource report to eng leads; tag-compliance % |
| Monthly (close +3 days) | Invoice-usage-GL reconciliation; ODC billing backup to Accounting; suspense cleared |
| Monthly (close +5 days) | Spend review with variance explanations to Finance leadership and, where requested, the client |
| Quarterly | Budget reset with program leads; commitment coverage review; catalog review |
| Annually | Policy review and CFO sign-off |

## 5. Controls scorecard (targets)
- Tag compliance (cost with a valid `project` tag or rule): >= 98 %.
- Unallocated spend at invoice time: $0 (cleared from suspense before billing).
- Median time to detect anomalies: <= 1 day; time to contain Sev 2: <= 2 business days.
- Reconciliation breaks open after close +5: 0.
- Requests decided within tier turnaround: >= 95 %.
