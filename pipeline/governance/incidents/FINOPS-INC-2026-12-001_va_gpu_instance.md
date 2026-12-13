# FINOPS-INC-2026-12-001: idle GPU instance in shared non-prod

> Worked example. The instance, costs and dates come from the portfolio's SYNTHETIC billing data; the people and times are invented for the exercise.

**Severity:** Sev 2 (raised to Sev 1 on discovery because it had run 26 days) · **Status:** Closed · **Project:** VA Disability Benefits & AI (`va-claims-ai`), environment dev · **Provider:** AWS GovCloud, account `nonprod-shared` (210000000003)

## Summary
A `g5.12xlarge` GPU instance named `va-claims-finetune-test` was launched on Nov 6 for a one-day model fine-tuning test and never stopped. It carried only a `name` tag, so it landed in the shared non-prod account with no project, env or team. It ran 24x7 for 25 days in November at about **$163/day**, roughly **$4,086** of excess cost. Before these controls it was found in the November month-end review on Dec 2. With the controls in `iac/`, the anomaly monitor would have alerted on **Nov 7** (one day of billing-data lag), and about **$3,760** would have been avoided.

## Timeline
| When | What |
|---|---|
| Nov 6 | Instance launched by a data scientist for a fine-tune experiment; daily EC2 cost in `nonprod-shared` jumps from ~$71 to ~$235. |
| Nov 7 (with controls) | Cost Anomaly Detection: SERVICE and LINKED_ACCOUNT monitors fire (impact $163, +230 %). Not configured in November. |
| Nov 11 | `va-claims-ai` FORECASTED 100 % budget alert (see `controls/budget_alert_log.csv`). Name-pattern rule had attributed it to the project. |
| Nov 24 / Nov 28 | ACTUAL 100 % and 120 % alerts on `va-claims-ai`. |
| Dec 2, 09:40 | Month-end review flags it in the dashboard anomaly table. Ticket opened. |
| Dec 2, 10:15 | Owner identified from the CloudTrail `RunInstances` event; confirmed the test finished Nov 6. |
| Dec 2, 11:00 | EBS snapshot taken, instance stopped. Daily cost back to baseline Dec 3. |
| Dec 4 | Instance terminated after owner confirms the snapshot holds the model artifacts. |
| Dec 8 | Billing exclusion posted; guardrails merged. Closed. |

## Impact
- Excess cost: $4,086 in November (Dec 1-2 run time is outside the dataset).
- Billing treatment: VA work runs through the Aquia Nava II JV with terms to confirm. Whatever the terms, idle GPU time fails the reasonableness test (FAR 31.201-3), so the excess is **excluded** from any client billing and moved to the unbillable charge code (`billing/reasonableness_exclusions_2026-11.csv`).
- Budget: drove `va-claims-ai` to 131 % of its $13,000 November budget.

## Root cause
1. Launch path allowed a GPU instance without `project`/`env`/`team` tags in a shared account.
2. No anomaly monitor existed; the only signal was a month-end report.
3. No maximum-runtime convention for experiments.

## Why the new controls catch it
| Control | File | Effect |
|---|---|---|
| SCP `DenyUntaggedCompute` | `iac/aws/policies/scp_cost_guardrails.json` | Launch fails without `project` and `env` tags. |
| SCP `DenyGpuOutsideApprovedAccounts` and `DenyLargeInstancesInNonProd` | same | GPU needs a `gpu-approved` principal tag; 12xlarge+ blocked in dev/staging. |
| Anomaly monitors (service, account, project tag) | `iac/aws/anomaly_detection.tf` | Alert on day 1 (Nov 7). |
| Project budget, forecast alert | `iac/aws/budgets.tf` | Forecast alert at Nov 11 even if the monitor missed it. |
| Non-prod budget action (manual approval) | `iac/aws/budget_actions.tf` | At 120 % FinOps can freeze new compute in non-prod. |
| Service catalog: GPU is "Restricted", 72-hour `expires` tag | `process/approved_service_catalog.csv` | Experiments get an expiry and an owner up front. |

## Follow-ups
- [x] Platform: nightly Lambda that stops dev instances past their `expires` tag (owner: platform-eng).
- [x] FinOps: add `nonprod-shared` EC2 to the weekly idle-resource report.
- [ ] AI platform: move fine-tune experiments to SageMaker training jobs with `MaxRuntimeInSeconds` and Spot.
