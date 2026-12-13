# Cloud, tool, token and platform spend: November 2026

_Synthetic data for demonstration. Prepared by FinOps. Covers AWS GovCloud, Azure Government, Google Cloud, SaaS tools and AI model APIs. All figures are **effective (amortized) cost** after commitment discounts and credits unless noted. Billed cost (cash) was $137,131._

## Summary

- **Total spend was $138,315, up $6,250 (+4.7%) from October** and $2,715 (+2.0%) against the combined monthly budget of $135,600.
- **CMS programs are 47% of spend**, in line with CMS being Nava's largest client (73% of federal obligations). Blue Button 2.0 ran $26,715 against an Open Enrollment budget of $27,500, and its cost per million API calls fell.
- **$26,090 (19%) sits on fixed-price orders**, where cloud overruns come out of margin. $47,941 is on T&M orders and can be billed as other direct costs, subject to each order's ODC terms.
- **2 unplanned anomalies in November cost about $5,544 above baseline.** The largest is an untagged GPU instance in the VA dev account, which is still running and will cost about $4,903 a month if left on.
- **AI model (token) spend was $16,197 (+3.6% MoM)**, 12% of total. Bedrock cost per 1,000 VA claims classified was $23.60 (-27.6%; October included a reprocessing spike).
- **84% of cloud spend was allocated by tags**; $3,630 (2.6%) could not be allocated to any project.

## Company context (real public data)

- Federal prime obligations to Nava total **$362.4M since FY2016** (USAspending). FY2024 $74.1M, FY2025 $86.7M, FY2026 $28.0M (down 68%, partly timing of CMS funding).
- HHS is 84% of obligations and CMS alone 73%. 98% ran through Nava's GSA MAS contract or BPAs on it. VA work runs through the Aquia Nava II joint venture ($29.4M obligated).
- Headcount is about 700 (Feb 2026). State work (Illinois, Massachusetts, Maryland, Minnesota, New Jersey, California) is not in USAspending.
- The programs below are real Nava awards. The cloud, tool and token spend attached to them is synthetic. [USAspending recipient profile](https://www.usaspending.gov/recipient/4a5ba8be-f336-2b9d-5169-fc227f96c3de-P)

## Spend by contract and billability

| Program | Vehicle | Award | Pricing | Billability | Spend | vs budget |
|---|---|---|---|---|---:|---:|
| CMS Blue Button 2.0 & Beneficiary FHIR Data | GSA MAS 47QTCA18D008M | 75FCMC24F0041 | T&M | Billable ODC (T&M) | $26,715 | -2.9% |
| CMS AB2D - Medicare claims data to Part D plans | GSA MAS 47QTCA18D008M | 75FCMC23F0009 | T&M | Billable ODC (T&M) | $21,225 | -16.8% |
| CMS Data Modernization (DMOD) 2.0 | CMS MPSM BPA 75FCMC19A0010 | 75FCMC23F0001 | FFP | Absorbed in fixed price (FFP) | $16,949 | +2.7% |
| Simpler Grants.gov (HHS SWIFT BPA) | HHS SWIFT BPA 75P00124A00012 | 75P00124F37001 | FFP | Absorbed in fixed price (FFP) | $9,141 | -3.8% |
| VA Disability Benefits & AI (Aquia Nava II JV) | VA SPRUCE IDIQ via Aquia Nava II JV | 36C10B25N00020002 / 0003 | Not public | Billable status to confirm | $17,096 | +31.5% |
| Illinois UI Claimant Portal | State contract (IDES) | not public | Not public | Billable status to confirm | $20,489 | +5.1% |
| Massachusetts PFML Claims Platform | State contract (DFML) | not public | Not public | Billable status to confirm | $11,037 | -11.7% |

| Billability | Spend | Share |
|---|---:|---:|
| Billable status to confirm | $48,621 | 35% |
| Billable ODC (T&M) | $47,941 | 35% |
| Absorbed in fixed price (FFP) | $26,090 | 19% |
| Indirect | $12,032 | 9% |
| Unallocated | $3,630 | 3% |

T&M orders can usually bill cloud and tool costs as other direct costs; fixed-price orders absorb them. State contract pricing is not public and needs confirming with contracts.

## Spend by category

| Category | Oct | Nov | Change | Change % |
|---|---:|---:|---:|---:|
| Cloud | $64,820 | $69,876 | $5,056 | +7.8% |
| Platform | $13,827 | $14,371 | $544 | +3.9% |
| Token | $15,641 | $16,197 | $556 | +3.6% |
| Tool | $37,777 | $37,870 | $93 | +0.2% |
| **Total** | **$132,065** | **$138,315** | **$6,250** | **+4.7%** |

Cloud is infrastructure and managed services on AWS, Azure and GCP. Platform is shared services (the AWS shared-services account, AWS Support, Datadog). Token is AI model usage (Bedrock, Azure OpenAI, Vertex AI, Anthropic and OpenAI APIs). Tool is per-seat SaaS (GitHub, Atlassian, PagerDuty).

## Spend by project against budget

| Project | Budget | Actual | Variance | vs budget | MoM change |
|---|---:|---:|---:|---:|---:|
| CMS Blue Button 2.0 & Beneficiary FHIR Data | $27,500 | $26,715 | -$785 | -2.9% | +1.9% |
| CMS AB2D - Medicare claims data to Part D plans | $25,500 | $21,225 | -$4,275 | -16.8% | -1.5% |
| Illinois UI Claimant Portal ⚠ | $19,500 | $20,489 | $989 | +5.1% | +9.1% |
| VA Disability Benefits & AI (Aquia Nava II JV) ⚠ | $13,000 | $17,096 | $4,096 | +31.5% | +35.8% |
| CMS Data Modernization (DMOD) 2.0 | $16,500 | $16,949 | $449 | +2.7% | -0.5% |
| Massachusetts PFML Claims Platform | $12,500 | $11,037 | -$1,463 | -11.7% | -0.1% |
| Simpler Grants.gov (HHS SWIFT BPA) | $9,500 | $9,141 | -$359 | -3.8% | -0.9% |
| Nava Labs AI R&D ⚠ | $6,000 | $6,551 | $551 | +9.2% | -0.7% |
| Unallocated | n/a | $3,630 | n/a | n/a | +0.5% |
| Corporate IT & Security | $2,800 | $2,753 | -$47 | -1.7% | +0.7% |
| Shared Platform & Tooling | $2,800 | $2,728 | -$72 | -2.6% | +1.7% |

Shared platform and tool costs are included in each project's actuals using the allocation rules at the end of this report. ⚠ marks projects more than 5% over budget.

## What changed

The largest month-over-month movements by project and service:

| Project | Service | Oct | Nov | Change |
|---|---|---:|---:|---:|
| VA Disability Benefits & AI (Aquia Nava II JV) | Amazon EC2 | $2,658 | $6,714 | $4,056 |
| Illinois UI Claimant Portal | Log Analytics | $3,279 | $4,615 | $1,336 |
| CMS Blue Button 2.0 & Beneficiary FHIR Data | Amazon ECS (Fargate) | $5,599 | $6,404 | $805 |
| VA Disability Benefits & AI (Aquia Nava II JV) | AWS Support (Business) | $623 | $950 | $327 |
| Illinois UI Claimant Portal | Datadog LOGS-15D | $184 | $459 | $275 |
| CMS AB2D - Medicare claims data to Part D plans | Amazon ECS (Fargate) | $4,820 | $4,552 | -$268 |
| CMS Blue Button 2.0 & Beneficiary FHIR Data | Amazon CloudWatch | $1,688 | $1,463 | -$225 |
| VA Disability Benefits & AI (Aquia Nava II JV) | Amazon Bedrock | $1,005 | $812 | -$193 |

- **VA Disability Benefits & AI, Aquia Nava II JV (+35.8% MoM, +31.5% vs budget).** Claim volume grew +11.7% to 86,000 claims, which drove Textract growth. Bedrock cost was lower than October, which included the reprocessing spike. The budget overrun and the rise in cost per claim come from the GPU instance in dev (see anomalies), not from production.
- **CMS Blue Button 2.0 (+1.9% MoM).** A full month of Medicare Open Enrollment traffic scaled Fargate, load balancer and log volume. Cost per million API calls fell, so the scale-up was efficient.
- **CMS DMOD 2.0 (+2.7% vs budget) is firm fixed price.** Any overrun here reduces margin rather than being billed, so its Glue ETL and storage growth should be reviewed with the program team.
- **Illinois UI Claimant Portal (+9.1% MoM, +5.1% vs budget).** Debug logging in dev raised Log Analytics and Datadog log ingestion. Azure OpenAI spend for the claimant assistant pilot keeps growing as adoption rises.
- **Massachusetts PFML Claims Platform (-11.7% vs budget).** Stays under budget because the SQL Database reservation bought in August saves about $3,537 a month against pay-as-you-go.

## Anomalies

| Status | Project | Env | Service | Dates | Baseline/day | Peak/day | Excess cost | Explanation |
|---|---|---|---|---|---:|---:|---:|---|
| Needs action | VA Disability Benefits & AI (Aquia Nava II JV) | dev | Amazon EC2 | 2026-11-06 to 2026-11-30 | $12 | $175 | $4,086 | g5.12xlarge GPU instance (Name=va-claims-finetune-test) running 24x7 since Nov 6; no project/env/team tags |
| Needs action | Illinois UI Claimant Portal | dev | Log Analytics | 2026-11-18 to 2026-11-30 | $17 | $160 | $1,458 | Log Analytics ingestion ~7x normal; verbose debug logging left on in IL dev |
| Needs action | VA Disability Benefits & AI (Aquia Nava II JV) | prod | Amazon Bedrock | 2026-10-14 to 2026-10-16 | $72 | $280 | $608 | Claude Sonnet token volume 4-5x normal; backlog reprocessing job retried in a loop |

Anomalies are flagged when daily cost exceeds 1.6x the trailing 14-day median and by more than $60 a day. An event stays open while cost remains elevated against the baseline at its start.

## AI model and token spend

| Provider | Model | Input tokens (M) | Output tokens (M) | Cost |
|---|---|---:|---:|---:|
| Anthropic | claude-sonnet-5-5 | 94,989 | 370.1 | $5,438 |
| Anthropic | claude-opus-5-5 | 24,892 | 129.8 | $3,576 |
| AWS | claude-sonnet-4-6 | 782 | 78.4 | $3,522 |
| Google Cloud | gemini-2.5-pro | 1,390 | 133.1 | $3,069 |
| AWS | claude-haiku-4-5 | 737 | 36.9 | $921 |
| OpenAI | gpt-4.1 | 136 | 11.4 | $363 |
| Microsoft | gpt-4o | 89 | 11.9 | $341 |
| Anthropic | claude-haiku-5-5 | 1,309 | 66.2 | $131 |
| OpenAI | gpt-4.1-mini | 90 | 8.9 | $50 |
| OpenAI | text-embedding-3-large | 31 | 0.0 | $4 |

- Token spend by provider: Anthropic $9,145, AWS $3,225, Google Cloud $3,069, OpenAI $417, Microsoft $341.
- Bedrock unit cost: $23.60 per 1,000 VA claims classified (Haiku triages every claim and Sonnet handles complex ones).
- Anthropic API (Claude Code for engineers, Nava Labs, VA evaluation harness) benefits from prompt caching: about 81% of input tokens were cache reads.
- Bedrock usage in the shared nonprod account has no tags, because on-demand model calls carry no resource tags. It is the largest part of the unallocated bucket.

## Unit economics

| Project | Unit | Oct | Nov | Change |
|---|---|---:|---:|---:|
| VA Disability Benefits & AI (Aquia Nava II JV) | per claim processed | $0.164 | $0.199 | +21.6% |
| CMS Blue Button 2.0 & Beneficiary FHIR Data | per 1M Blue Button API calls | $369.33 | $303.58 | -17.8% |
| CMS AB2D - Medicare claims data to Part D plans | per 1M claims records delivered | $29.93 | $28.49 | -4.8% |
| Illinois UI Claimant Portal | per UI claim filed | $0.329 | $0.325 | -1.3% |
| Massachusetts PFML Claims Platform | per PFML application | $0.244 | $0.235 | -3.7% |

Unit cost uses fully allocated spend (direct plus shared platform and tools) divided by the program's business volume.

## Commitments, credits and allocation quality

- **AWS Compute Savings Plan:** 95.9% utilization, 36% coverage of eligible EC2 usage, $1,145 saved this month against on-demand.
- **Azure SQL reservation (Massachusetts PFML):** 100% utilized, $3,537 saved this month. Actual cost shows the $14,400 purchase in August; this report amortizes it over 12 months.
- **Credits applied:** AWS $1,218, Google Cloud $73.
- **Allocation:** 84% of cloud spend was allocated by tags, the rest by naming rules or account defaults. $3,630 remains unallocated after shared-cost rules:
  - AWS / nonprod-shared / Amazon Bedrock: $2,413
  - AWS / nonprod-shared / Amazon EC2: $1,111
  - Datadog / invoice / Datadog INFRA-PRO: $60
  - Datadog / invoice / Datadog LOGS-15D: $31
  - Datadog / invoice / Datadog LOGS-INGEST: $15

## Recommended actions

| # | Action | Owner | Est. monthly impact |
|---|---|---|---:|
| 1 | Stop or schedule the g5.12xlarge GPU instance in VA dev; require project/env/team tags with an SCP or tag policy | ai-platform | $4,903 |
| 2 | Turn off debug logging in IL dev and add a daily ingestion cap on the dev Log Analytics workspace | states-delivery | $3,365 |
| 3 | Route nonprod Bedrock calls through tagged application inference profiles so token spend is allocable | ai-platform | $2,413 allocated |
| 4 | Delete orphaned EBS volumes and snapshots in the nonprod account after owner confirmation | platform-eng | $1,111 |
| 5 | Add a retry cap and alert to the VA reprocessing job that looped in October | ai-platform | avoids repeat spikes |
| 6 | Review Savings Plan size before CMS Open Enrollment ends Dec 7, since Fargate demand will drop | cms-delivery | protects utilization |

## Method

1. Native exports are loaded as delivered: AWS CUR 2.0, Azure Cost Management (EA schema 2024-08-01), GCP standard billing export, SaaS invoices, Anthropic and OpenAI usage and cost exports.
2. Each is mapped to FOCUS 1.2 columns (BilledCost, EffectiveCost, ListCost, ChargeCategory, ServiceCategory and others), so every provider uses one schema.
3. Direct allocation, first match wins: tag, normalized tag, naming rule, account or subscription default, otherwise Unallocated.
4. Shared costs: the AWS shared-services account and Support are spread pro rata on each project's direct AWS spend; Datadog by its usage attribution (hosts, APM hosts, log GB per project tag); GitHub, Copilot and Claude Code by engineering seats; Jira and Confluence by headcount; PagerDuty by on-call users.
5. The pipeline checks that allocation conserves total cost to the cent.