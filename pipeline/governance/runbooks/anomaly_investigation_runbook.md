# Runbook: investigating unexpected spend

**Applies to:** every alert from AWS Budgets, AWS Cost Anomaly Detection, Azure Cost Management budgets and anomaly alerts, GCP budgets, and the FOCUS-based detector in `scripts/05_governance_controls.py` (which covers Anthropic, OpenAI and SaaS, where no native anomaly service exists).
**Owner:** FinOps manager. **Clock starts:** when the alert lands in `#finops-alerts`.
**Data note:** examples use the portfolio's SYNTHETIC billing data.

## Severity and response times

| Severity | Trigger | Acknowledge | Contain | Who is told |
|---|---|---|---|---|
| Sev 1 | Impact >= $1,000/day, or any spend on a T&M order that will exceed its ODC ceiling, or suspected compromise (crypto-mining, leaked key) | 1 hour | Same day | Program director, Security, CFO delegate |
| Sev 2 | Impact >= $100/day and >= 40 % over baseline (the anomaly-monitor rule) | 4 business hours | 2 business days | Project lead, Finance BP |
| Sev 3 | Forecast > 100 % of monthly budget, no single anomaly | 1 business day | Before month end | Project lead |
| Info | 50 % / 80 % actual-to-budget notices | None | n/a | Project lead (email only) |

## Steps

1. **Acknowledge** in the alert thread and open a ticket (`FINOPS-INC-<date>-<n>`). Paste the alert payload.
2. **Size it.** Pull daily cost for the monitor's dimension for the last 30 days. Record baseline (trailing 14-day median), current daily, excess per day, start date.
   ```sql
   -- FOCUS 1.2, any provider
   SELECT ChargePeriodStart::date d, ServiceName, SubAccountName, ResourceId, SUM(EffectiveCost) cost
   FROM focus WHERE ChargePeriodStart >= current_date - 30 AND x_Project = :project
   GROUP BY 1,2,3,4 ORDER BY d, cost DESC;
   ```
3. **Find the resource.** Drill from service to usage type to resource id. AWS: CUR `line_item_resource_id`, `line_item_usage_type`. Azure: `ResourceId`, `MeterName`. Tokens: workspace / project id and API key name.
4. **Find the owner.** In order: `owner`/`project` tags; account map (`reference/account_map.csv`); name-pattern rules; CloudTrail `RunInstances`/`CreateX` event `userIdentity`; Azure Activity Log `caller`; API-key owner in the Anthropic/OpenAI console.
5. **Classify** (pick one): *expected* (planned launch, scale-up, open enrollment), *waste* (idle, oversized, forgotten, debug left on), *defect* (retry loop, runaway job), *pricing* (rate change, commitment expiry, credit ended), *security* (unknown principal, unusual region). Security goes to the security on-call immediately and the FinOps steps pause.
6. **Contain** with the owner's agreement: stop/scale down, snapshot then stop (never terminate without the owner), set a Log Analytics daily cap, revoke or rate-limit an API key, pause a job. For Sev 1 with no owner reachable in 1 hour, the platform on-call may stop non-prod resources.
7. **Fix the control gap.** Why did a guardrail not stop it? Add the tag, policy, SCP, budget or monitor that would have. Link the IaC change.
8. **Account for it.**
   - Quantify excess = (actual - baseline) for each day of the event.
   - Decide treatment: on a T&M order, waste is *not* billed to the client (FAR 31.201-3 reasonableness); post an exclusion in `billing/reasonableness_exclusions_<month>.csv` and move the cost to the unbillable charge code. On FFP the cost hits margin; note it in the EAC.
   - Request vendor credits where a provider fault is involved.
9. **Close** with a short write-up (template below) in `incidents/`, and add it to the monthly spend review.

## Measures tracked
- Time to detect (usage start to alert) and time to contain (alert to cost back to baseline).
- Excess cost per incident and avoided cost (excess per day x days saved versus the month-end review).
- Share of incidents that led to a new or changed guardrail.

## Write-up template
```
ID / severity / status
Summary (2 lines)
Timeline (detected, acknowledged, owner found, contained, closed)
Impact: excess $, days, projects and contracts touched, billing treatment
Root cause / why controls missed it
Fixes (link to IaC or policy change) and owners
```
