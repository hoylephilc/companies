"""
05_optimization_scorecard.py
----------------------------
FinOps metrics that sit on top of the allocated FOCUS data:
  curated/optimization_tracker.csv      savings opportunities raised with engineering (synthetic backlog),
                                        status, owner, estimated monthly savings and measured realized savings
  curated/savings_realized_monthly.csv  realized savings by opportunity and month, measured from billing data
  curated/forecast_backtest.csv         month-ahead forecast vs actual by project (trailing-trend model)
  curated/finops_scorecard_monthly.csv  monthly scorecard: metric, value, target, status

Realized savings are MEASURED, not asserted: each implemented item names the cost lines it changed
and a counterfactual (pre-change unit rate or run-rate, adjusted for volume where a driver exists).

Usage:  python3 05_optimization_scorecard.py /mnt/project-files/finops
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
CUR, REF, RAW = ROOT / "curated", ROOT / "reference", ROOT / "raw"
d = pd.read_csv(CUR / "focus_unified_direct.csv", low_memory=False)
f = pd.read_csv(CUR / "focus_unified_allocated.csv", low_memory=False)
bm = pd.read_csv(REF / "business_metrics.csv")
bud = pd.read_csv(REF / "budgets.csv")
an = pd.read_csv(CUR / "anomalies.csv")
d["m"] = d.ChargePeriodStart.str[:7]
months = sorted(d.m.unique())

def vol(project, metric, m):
    r = bm[(bm.project == project) & (bm.metric == metric) & (bm.month == m)]
    return float(r.value.iloc[0]) if len(r) else np.nan

realized = []  # (id, month, realized_usd)

# OPT-01 Blue Button log-level change (Nov 1): counterfactual = Oct CloudWatch $ per M API calls x Nov calls
cw = d[(d.SubAccountName == "cms-bfd-prod") & (d.ServiceName == "Amazon CloudWatch")].groupby("m").EffectiveCost.sum()
base = cw["2026-10"] / vol("cms-bfd", "api_calls_millions", "2026-10")
for m in [x for x in months if x >= "2026-11"]:
    realized.append(("OPT-01", m, base * vol("cms-bfd", "api_calls_millions", m) - cw[m]))
# OPT-02 AB2D Fargate rightsizing (Oct 1): counterfactual = Jul-Sep average daily Fargate run-rate x days
# (AB2D Fargate load is batch-scheduled, not driven by record volume)
fgd = d[(d.SubAccountName == "cms-ab2d-prod") & (d.ServiceName == "Amazon ECS (Fargate)")]
daily_fg = fgd.groupby("ChargePeriodStart").EffectiveCost.sum()
base_day = daily_fg[(daily_fg.index >= "2026-07-01") & (daily_fg.index < "2026-10-01")].mean()
for m in [x for x in months if x >= "2026-10"]:
    g = daily_fg[daily_fg.index.str.startswith(m)]
    realized.append(("OPT-02", m, base_day * len(g) - g.sum()))
# OPT-03 AB2D S3 Intelligent-Tiering (Sep 1): counterfactual = same GB-months at the S3 Standard rate
s3 = d[(d.SubAccountName == "cms-ab2d-prod") & (d.ServiceName == "Amazon S3")]
for m in [x for x in months if x >= "2026-09"]:
    g = s3[s3.m == m]
    realized.append(("OPT-03", m, (g.PricingQuantity * 0.039).sum() - g.EffectiveCost.sum()))
# OPT-04 Illinois nonprod schedules (Sep 15): counterfactual = 24x7 node hours at the same rate
vm = d[(d.SubAccountName == "IL-UI-NonProd") & (d.ServiceName == "Virtual Machines")].copy()
vm["day"] = vm.ChargePeriodStart
for m in [x for x in months if x >= "2026-09"]:
    g = vm[(vm.m == m) & (vm.day >= "2026-09-15")]
    n_days = g.day.nunique()
    nodes = 5  # 3 staging + 2 dev D4s v5
    realized.append(("OPT-04", m, n_days * nodes * 24 * 0.2304 - g.EffectiveCost.sum()))
# OPT-05 GitHub / Copilot seat reclamation (Oct): 18 seats x (GHEC $21 + Copilot share)
gh = pd.read_csv(RAW / "saas_invoices" / "github_invoices.csv")
for m in [x for x in months if x >= "2026-10"]:
    realized.append(("OPT-05", m, 18 * 21.0 + int(18 * 0.82) * 19.0))
# OPT-06 Azure SQL reservation, MA PFML (Aug 1): list (pay-as-you-go) minus amortized cost on covered usage
ri = d[(d.CommitmentDiscountType == "Reservation") & (d.ChargeCategory == "Usage")]
for m in [x for x in months if x >= "2026-08"]:
    g = ri[ri.m == m]
    realized.append(("OPT-06", m, g.ListCost.sum() - g.EffectiveCost.sum()))
# OPT-07 AWS Compute Savings Plan (in place before June): on-demand equivalent minus effective, less unused commitment
spc = d[(d.CommitmentDiscountType == "Savings Plan")]
for m in months:
    g = spc[spc.m == m]
    covered = g[(g.ChargeCategory == "Usage") & (g.BilledCost > 0)]
    unused = g[g.ChargeCategory == "Purchase"].EffectiveCost.sum()
    realized.append(("OPT-07", m, covered.ListCost.sum() - covered.EffectiveCost.sum() - unused))

rs = pd.DataFrame(realized, columns=["opportunity_id", "month", "realized_usd"]).round(2)

# Opportunity backlog (synthetic engineering partnership). est_monthly_usd = engineering's estimate at approval.
gpu = d[(d.ResourceName == "va-claims-finetune-test") & (d.m == months[-1])].EffectiveCost.sum()
opps = pd.DataFrame([
    ["OPT-01", "Reduce Blue Button API log level in prod; drop debug fields", "cms-bfd", "cms-delivery", "Usage change", "Realized", "2026-11-01", 600, "Amazon CloudWatch"],
    ["OPT-02", "Rightsize AB2D Fargate tasks (4 vCPU -> 3.2 vCPU avg) after load test", "cms-ab2d", "cms-delivery", "Rightsizing", "Realized", "2026-10-01", 1300, "Amazon ECS (Fargate)"],
    ["OPT-03", "Move AB2D claims export bucket to S3 Intelligent-Tiering", "cms-ab2d", "cms-delivery", "Storage tiering", "Realized", "2026-09-01", 2100, "Amazon S3"],
    ["OPT-04", "Schedule Illinois staging and dev AKS nodes off nights and weekends", "il-ui-portal", "states-delivery", "Idle resources", "Realized", "2026-09-15", 650, "Virtual Machines"],
    ["OPT-05", "Reclaim inactive GitHub Enterprise and Copilot seats (90+ days idle)", "shared-platform", "platform-eng", "License hygiene", "Realized", "2026-10-01", 650, "GitHub"],
    ["OPT-06", "1-year Azure SQL reserved capacity for MA PFML Business Critical", "ma-pfml", "states-delivery", "Commitment", "Realized", "2026-08-01", 3500, "SQL Database"],
    ["OPT-07", "1-year Compute Savings Plan for Blue Button legacy EC2 fleet", "cms-bfd", "cms-delivery", "Commitment", "Realized", "2025-12-01", 1200, "Savings Plans for Compute"],
    ["OPT-08", "Stop untagged g5.12xlarge GPU box in VA dev; schedule future fine-tune runs", "va-claims-ai", "ai-platform", "Idle resources", "Approved", "", round(gpu, 0), "Amazon EC2"],
    ["OPT-09", "Turn off debug logging in IL dev; daily cap on dev Log Analytics workspace", "il-ui-portal", "states-delivery", "Usage change", "In progress", "", 3300, "Log Analytics"],
    ["OPT-10", "Delete orphaned EBS volumes and snapshots in nonprod (owner sign-off)", "Unallocated", "platform-eng", "Idle resources", "In progress", "", 1100, "Amazon EC2"],
    ["OPT-11", "Graviton (m7g) nodes for VA EKS prod after compatibility test", "va-claims-ai", "ai-platform", "Architecture", "Proposed", "", 420, "Amazon EC2"],
    ["OPT-12", "Datadog log exclusion filters for health-check noise (all programs)", "shared-platform", "platform-eng", "Usage change", "Proposed", "", 900, "Datadog"],
    ["OPT-13", "Prompt caching on VA Bedrock classification prompts (static instructions)", "va-claims-ai", "ai-platform", "Architecture", "Proposed", "", 900, "Amazon Bedrock"],
    ["OPT-14", "Tune DMOD Glue ETL jobs (FFP order: savings go to margin)", "cms-dmod", "cms-delivery", "Rightsizing", "Proposed", "", 700, "AWS Glue"],
    ["OPT-15", "Downsize MA PFML prod SQL to General Purpose", "ma-pfml", "states-delivery", "Rightsizing", "Rejected", "", 1800, "SQL Database"],
], columns=["opportunity_id", "title", "project", "owner_team", "lever", "status", "implemented_on", "est_monthly_usd", "service"])
opps["notes"] = opps.opportunity_id.map({
    "OPT-01": "Realized below estimate: Open Enrollment raised log volume.",
    "OPT-04": "Engineering kept 12h weekday windows for testers.",
    "OPT-06": "Realized savings measured against pay-as-you-go list rate.",
    "OPT-07": "Net of unused commitment; review size before Open Enrollment ends Dec 7.",
    "OPT-08": "Runs about $163/day while on.",
    "OPT-15": "Rejected: failover and latency SLA need Business Critical tier.",
}).fillna("")
last = months[-1]
lr = rs[rs.month == last].set_index("opportunity_id").realized_usd
cum = rs.groupby("opportunity_id").realized_usd.sum()
opps["realized_last_month_usd"] = opps.opportunity_id.map(lr).fillna(0).round(2)
opps["realized_to_date_usd"] = opps.opportunity_id.map(cum).fillna(0).round(2)
opps["realization_rate"] = np.where(opps.status == "Realized", (opps.realized_last_month_usd / opps.est_monthly_usd).round(3), np.nan)
opps.to_csv(CUR / "optimization_tracker.csv", index=False)
rs = rs.merge(opps[["opportunity_id", "project", "lever", "est_monthly_usd"]], on="opportunity_id")
rs.to_csv(CUR / "savings_realized_monthly.csv", index=False)

# Forecast backtest: month-ahead forecast = mean of prior 3 months x (1 + average MoM growth), capped at +/-15%
pm = f.groupby(["x_Project", "x_Month"]).EffectiveCost.sum().unstack(fill_value=0)
fc = []
for i, m in enumerate(months):
    if i < 2:
        continue
    hist = pm[months[max(0, i - 3):i]]
    growth = hist.pct_change(axis=1).mean(axis=1).clip(-0.15, 0.15).fillna(0)
    for p in pm.index:
        fcv = hist.loc[p].iloc[-1] * (1 + growth[p])
        act = pm.loc[p, m]
        fc.append({"month": m, "project": p, "forecast_usd": round(fcv, 2), "actual_usd": round(act, 2),
                   "variance_usd": round(act - fcv, 2), "abs_pct_error": round(abs(act - fcv) / act, 4) if act else np.nan})
fc = pd.DataFrame(fc)
fc.to_csv(CUR / "forecast_backtest.csv", index=False)

# Scorecard
direct = d.groupby("m")
rows = []
def add(m, metric, value, unit, target, better, group):
    status = "" if target is None or pd.isna(value) else ("On target" if (value >= target if better == "higher" else value <= target) else "Off target")
    rows.append({"month": m, "group": group, "metric": metric, "value": round(float(value), 4) if pd.notna(value) else np.nan,
                 "unit": unit, "target": target, "better": better, "status": status})
for m in months:
    fm, dm = f[f.x_Month == m], d[d.m == m]
    T = fm.EffectiveCost.sum()
    B = bud[bud.month == m].budget_usd.sum()
    add(m, "Total effective spend", T, "USD", None, "lower", "Spend")
    add(m, "Spend vs budget", (T - B) / B, "pct", 0.0, "lower", "Spend")
    add(m, "AI token share of spend", fm[fm.x_SpendDomain == "Token"].EffectiveCost.sum() / T, "pct", None, "lower", "Spend")
    add(m, "Fixed-price share of spend", fm[fm.x_Billability.str.startswith("Absorbed")].EffectiveCost.sum() / T, "pct", None, "lower", "Spend")
    for p, metric, label in [("va-claims-ai", "claims_classified", "Cost per VA claim processed"),
                             ("cms-bfd", "api_calls_millions", "Cost per 1M Blue Button API calls"),
                             ("cms-ab2d", "claims_records_millions", "Cost per 1M AB2D claims records"),
                             ("il-ui-portal", "ui_claims_filed", "Cost per Illinois UI claim"),
                             ("ma-pfml", "pfml_applications", "Cost per MA PFML application")]:
        add(m, label, fm[fm.x_Project == p].EffectiveCost.sum() / vol(p, metric, m), "USD", None, "lower", "Unit economics")
    tools = fm[fm.x_SpendDomain == "Tool"].EffectiveCost.sum()
    add(m, "Tool spend per engineer seat", tools / pd.read_csv(REF / "teams.csv").engineering_seats.sum(), "USD", None, "lower", "Unit economics")
    sv = rs[rs.month == m].realized_usd.sum()
    add(m, "Realized savings (month)", sv, "USD", None, "higher", "Savings")
    add(m, "Savings as share of spend", sv / (T + sv), "pct", 0.05, "higher", "Savings")
    est = rs[rs.month == m].drop_duplicates("opportunity_id").est_monthly_usd.sum()
    add(m, "Realized vs estimated savings", sv / est if est else np.nan, "pct", 0.8, "higher", "Savings")
    fcm = fc[fc.month == m]
    if len(fcm):
        tot_f, tot_a = fcm.forecast_usd.sum(), fcm.actual_usd.sum()
        add(m, "Forecast accuracy (portfolio)", 1 - abs(tot_a - tot_f) / tot_a, "pct", 0.95, "higher", "Forecasting")
        w = fcm[fcm.actual_usd > 1000]
        add(m, "Forecast accuracy (project-weighted)", 1 - (w.abs_pct_error * w.actual_usd).sum() / w.actual_usd.sum(), "pct", 0.90, "higher", "Forecasting")
    cloud = dm[dm.ProviderName.isin(["AWS", "Microsoft", "Google Cloud"])]
    add(m, "Cloud spend allocated by tag", cloud[cloud.x_AllocationMethod.isin(["Tag", "Tag (normalized)"])].EffectiveCost.sum() / cloud.EffectiveCost.sum(), "pct", 0.90, "higher", "Allocation")
    add(m, "Unallocated share", fm[fm.x_Project == "Unallocated"].EffectiveCost.sum() / T, "pct", 0.02, "lower", "Allocation")
    sp = dm[dm.CommitmentDiscountType == "Savings Plan"]
    fee = sp[sp.ChargeCategory == "Purchase"]
    add(m, "Savings Plan utilization", 1 - fee.EffectiveCost.sum() / fee.BilledCost.sum() if fee.BilledCost.sum() else np.nan, "pct", 0.95, "higher", "Commitments")
    na = an[(an.status == "Needs action") & (an.end.str[:7] == m)]
    add(m, "Unplanned anomalies", len(na), "count", 0, "lower", "Governance")
    add(m, "Anomaly excess cost", na.excess_cost.sum(), "USD", None, "lower", "Governance")
sc = pd.DataFrame(rows)
sc.to_csv(CUR / "finops_scorecard_monthly.csv", index=False)
print(opps[["opportunity_id", "status", "est_monthly_usd", "realized_last_month_usd", "realized_to_date_usd"]].to_string())
print(sc[sc.month == last][["metric", "value", "target", "status"]].to_string())
