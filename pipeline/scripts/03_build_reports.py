"""
03_build_reports.py
-------------------
Builds the recurring outputs from the allocated FOCUS dataset:
  dashboard/dashboard_data.json          compact aggregates the dashboard reads
  dashboard/finops_dashboard.html        self-contained dashboard (template + data)
  curated/monthly_summary_by_project.csv pivot for Excel / finance
  reports/monthly_spend_report_<month>.md month-end spend report with variance commentary

Usage:  python3 03_build_reports.py /mnt/project-files/finops [YYYY-MM]
"""
import json, sys
from pathlib import Path
import pandas as pd

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
CUR, REF = ROOT / "curated", ROOT / "reference"
f = pd.read_csv(CUR / "focus_unified_allocated.csv", low_memory=False)
d = pd.read_csv(CUR / "focus_unified_direct.csv", low_memory=False)
an = pd.read_csv(CUR / "anomalies.csv")
projects = pd.read_csv(REF / "projects.csv")
budgets = pd.read_csv(REF / "budgets.csv")
bm = pd.read_csv(REF / "business_metrics.csv")
MONTH = sys.argv[2] if len(sys.argv) > 2 else sorted(f.x_Month.unique())[-1]
months = sorted(f.x_Month.unique())
PREV = months[months.index(MONTH) - 1]
PNAME = dict(zip(projects.project_key, projects.project_name)) | {"Unallocated": "Unallocated"}

# Known business events used to label anomalies as expected vs. needs action
KNOWN = [{"project": "cms-bfd", "start": "2026-10-15", "end": "2026-12-07", "label": "Medicare Open Enrollment (Oct 15 - Dec 7) drives Blue Button API traffic - planned scale-up"}]
def classify(r):
    for k in KNOWN:
        if r.project == k["project"] and k["start"] <= r.start <= k["end"]:
            return "Expected", k["label"]
    notes = {("AWS", "Amazon EC2", "dev"): "g5.12xlarge GPU instance (Name=va-claims-finetune-test) running 24x7 since Nov 6; no project/env/team tags",
             ("AWS", "Amazon Bedrock", "prod"): "Claude Sonnet token volume 4-5x normal; backlog reprocessing job retried in a loop",
             ("Microsoft", "Log Analytics", "dev"): "Log Analytics ingestion ~7x normal; verbose debug logging left on in IL dev"}
    return "Needs action", notes.get((r.provider, r.service, r.environment), "")
an[["status", "explanation"]] = [classify(r) for r in an.itertuples()]
an.to_csv(CUR / "anomalies.csv", index=False)

# ---------------------------------------------------------------- dashboard aggregates
dims = ["x_Month", "ProviderName", "x_SpendDomain", "ServiceCategory", "ServiceName", "x_Project", "x_Environment", "x_Team", "x_CostType", "ChargeCategory", "x_Billability"]
agg = f.groupby(dims, dropna=False)[["EffectiveCost", "BilledCost", "ListCost"]].sum().reset_index()
agg = agg[(agg.EffectiveCost.abs() > 0.005) | (agg.BilledCost.abs() > 0.005)]
dicts = {c: sorted(agg[c].fillna("").astype(str).unique().tolist()) for c in dims}
rows = [[dicts[c].index(str(v) if pd.notna(v) else "") for c, v in zip(dims, r[:len(dims)])] + [round(x, 2) for x in r[len(dims):]]
        for r in agg.itertuples(index=False)]
daily = (d[d.ChargePeriodStart.str[:7].isin(months) & (d.ChargeCategory == "Usage") & d.ProviderName.isin(["AWS", "Microsoft", "Google Cloud", "Anthropic", "OpenAI"])].groupby(["ChargePeriodStart", "ProviderName", "x_Project"]).EffectiveCost.sum().round(2).reset_index())
tok = (f[f.x_SpendDomain == "Token"].groupby(["x_Month", "ProviderName", "x_Model", "x_Project"])
       [["x_InputTokens", "x_OutputTokens", "x_CachedTokens", "EffectiveCost", "BilledCost"]].sum().reset_index())
tok = tok[tok.x_Model.notna() & (tok.x_Model != "")]
alloc_cov = f.groupby(["x_Month", "x_AllocationMethod"]).EffectiveCost.sum().round(2).reset_index()
PUB = ROOT / "public_data"
fy = pd.read_csv(PUB / "nava_federal_obligations_by_fiscal_year.csv")
fy = fy[fy.fiscal_year.str.match(r"FY20(1[9]|2[0-6])")]
ag = pd.read_csv(PUB / "nava_federal_obligations_by_agency.csv")
agcol = [c for c in ag.columns if "agency" in c.lower()][0]
obcol = [c for c in ag.columns if "obligat" in c.lower() and "mirror" not in c.lower()][0]
public = {"fy": fy[["fiscal_year", "total_obligated_usd", "cms_obligated_usd"]].values.tolist(),
          "agencies": ag[~ag[agcol].astype(str).str.upper().str.startswith("TOTAL")][[agcol, obcol]].sort_values(obcol, ascending=False).head(6).values.tolist(),
          "total": 362408114.83, "headcount": "about 700 (Feb 2026)", "vehicleShare": 0.98, "jv": 29405419.39,
          "source": "https://www.usaspending.gov/recipient/4a5ba8be-f336-2b9d-5169-fc227f96c3de-P"}
UNITS = [["va-claims-ai", "claims_classified", "per claim processed", 1], ["cms-bfd", "api_calls_millions", "per 1M Blue Button API calls", 1],
         ["cms-ab2d", "claims_records_millions", "per 1M claims records delivered", 1], ["il-ui-portal", "ui_claims_filed", "per UI claim filed", 1],
         ["ma-pfml", "pfml_applications", "per PFML application", 1]]
def opt_csv(name):
    p_ = CUR / name
    return pd.read_csv(p_).fillna("").to_dict("records") if p_.exists() else []
data = {
    "tracker": opt_csv("optimization_tracker.csv"), "savings": opt_csv("savings_realized_monthly.csv"),
    "forecast": opt_csv("forecast_backtest.csv"), "scorecard": opt_csv("finops_scorecard_monthly.csv"),
    "links": json.loads((ROOT / "dashboard" / "links.json").read_text()) if (ROOT / "dashboard" / "links.json").exists() else [],
    "public": public, "unitDefs": UNITS,
    "generated": pd.Timestamp.now().strftime("%Y-%m-%d"), "reportMonth": MONTH, "months": months, "dims": dims, "dicts": dicts, "rows": rows,
    "daily": daily.values.tolist(),
    "tokens": tok.round(2).values.tolist(),
    "budgets": budgets.values.tolist(), "metrics": bm.values.tolist(),
    "projects": projects.fillna("").values.tolist(),
    "anomalies": an.fillna("").to_dict("records"),
    "allocation": alloc_cov.values.tolist(),
}
(ROOT / "dashboard").mkdir(exist_ok=True)
js = json.dumps(data, separators=(",", ":"))
(ROOT / "dashboard" / "dashboard_data.json").write_text(js)
tpl = (ROOT / "scripts" / "dashboard_template.html")
if tpl.exists():
    (ROOT / "dashboard" / "finops_dashboard.html").write_text(tpl.read_text().replace("/*__DATA__*/null", js))

# ---------------------------------------------------------------- monthly summary pivot
piv = f.pivot_table(index=["x_Project", "x_SpendDomain"], columns="x_Month", values="EffectiveCost", aggfunc="sum", fill_value=0).round(2)
piv.to_csv(CUR / "monthly_summary_by_project.csv")

# ---------------------------------------------------------------- monthly report
def usd(x, dec=0):
    s = f"${abs(x):,.{dec}f}"
    return "-" + s if x < 0 else s
def pct(a, b):
    return (a - b) / b * 100 if b else float("nan")
def sp(x):
    return f"{x:+.1f}%"

cur, prv = f[f.x_Month == MONTH], f[f.x_Month == PREV]
T, P = cur.EffectiveCost.sum(), prv.EffectiveCost.sum()
B = cur.BilledCost.sum()
dom = pd.DataFrame({"cur": cur.groupby("x_SpendDomain").EffectiveCost.sum(), "prv": prv.groupby("x_SpendDomain").EffectiveCost.sum()}).fillna(0)
bud = budgets[budgets.month == MONTH].set_index("project").budget_usd
pr = pd.DataFrame({"cur": cur.groupby("x_Project").EffectiveCost.sum(), "prv": prv.groupby("x_Project").EffectiveCost.sum()}).fillna(0)
pr["budget"] = bud.reindex(pr.index)
pr = pr.sort_values("cur", ascending=False)
budget_total = bud.sum()

svc = pd.DataFrame({"cur": cur.groupby(["x_Project", "ServiceName"]).EffectiveCost.sum(), "prv": prv.groupby(["x_Project", "ServiceName"]).EffectiveCost.sum()}).fillna(0)
svc["delta"] = svc.cur - svc.prv
movers = svc.reindex(svc.delta.abs().sort_values(ascending=False).index).head(8)

dc = d[d.ChargePeriodStart.str[:7] == MONTH]
direct_total = dc.EffectiveCost.sum()
tagged = dc[dc.x_AllocationMethod.isin(["Tag", "Tag (normalized)"])].EffectiveCost.sum()
cloud_rows = dc[dc.ProviderName.isin(["AWS", "Microsoft", "Google Cloud"])]
cloud_tagged = cloud_rows[cloud_rows.x_AllocationMethod.isin(["Tag", "Tag (normalized)"])].EffectiveCost.sum() / cloud_rows.EffectiveCost.sum() * 100
unalloc = cur[cur.x_Project == "Unallocated"].EffectiveCost.sum()
un_detail = cur[cur.x_Project == "Unallocated"].fillna({"SubAccountName": "invoice"}).groupby(["ProviderName", "SubAccountName", "ServiceName"]).EffectiveCost.sum().sort_values(ascending=False)

sp_fee = dc[dc.ServiceName == "Savings Plans for Compute"]
aws_raw = pd.concat([pd.read_csv(p) for p in sorted((ROOT / "raw" / "aws_cur2").glob(f"cur2_{MONTH}.csv"))])
fee = aws_raw[aws_raw.line_item_line_item_type == "SavingsPlanRecurringFee"]
sp_util = fee.savings_plan_used_commitment.sum() / fee.savings_plan_total_commitment_to_date.sum() * 100
cov = aws_raw[aws_raw.line_item_line_item_type == "SavingsPlanCoveredUsage"]
ec2_od = aws_raw[(aws_raw.line_item_product_code == "AmazonEC2") & (aws_raw.line_item_line_item_type == "Usage") & (aws_raw.product_product_family == "Compute Instance")]
sp_cov = cov.line_item_unblended_cost.sum() / (cov.line_item_unblended_cost.sum() + ec2_od.line_item_unblended_cost.sum()) * 100
sp_savings = (cov.line_item_unblended_cost.sum() - pd.to_numeric(cov.savings_plan_savings_plan_effective_cost).sum())
ri_eff = dc[(dc.CommitmentDiscountType == "Reservation") & (dc.ChargeCategory == "Usage")]
ri_savings = ri_eff.ListCost.sum() - ri_eff.EffectiveCost.sum()
credits = cur[cur.ChargeCategory == "Credit"].groupby("ProviderName").BilledCost.sum()

tk = f[(f.x_SpendDomain == "Token")]
tk_m = tk.groupby("x_Month").EffectiveCost.sum()
tk_cur = tk[tk.x_Month == MONTH]
tk_prov = tk_cur.groupby("ProviderName").EffectiveCost.sum().sort_values(ascending=False)
tk_model = tk_cur.groupby(["ProviderName", "x_Model"])[["x_InputTokens", "x_OutputTokens", "EffectiveCost"]].sum().sort_values("EffectiveCost", ascending=False)
claims = bm[(bm.month == MONTH) & (bm.metric == "claims_classified")].value.iloc[0]
claims_p = bm[(bm.month == PREV) & (bm.metric == "claims_classified")].value.iloc[0]
va_tok = lambda m: f[(f.x_Month == m) & (f.x_Project == "va-claims-ai") & (f.ServiceName == "Amazon Bedrock") & (f.x_Environment == "prod") & (f.ChargeCategory == "Usage")].EffectiveCost.sum()
cpk, cpk_p = va_tok(MONTH) / claims * 1000, va_tok(PREV) / claims_p * 1000

unit = []
for p_, metric, label, per in UNITS:
    v = lambda m: bm[(bm.month == m) & (bm.metric == metric) & (bm.project == p_)].value.iloc[0]
    c = lambda m: f[(f.x_Month == m) & (f.x_Project == p_)].EffectiveCost.sum()
    unit.append((PNAME[p_], label, c(MONTH) / v(MONTH) * per, c(PREV) / v(PREV) * per))
bill = cur.groupby("x_Billability").EffectiveCost.sum()
cms_share = cur[cur.x_Project.str.startswith("cms-")].EffectiveCost.sum() / T * 100
dmod = None
an_cur = an[an.end.str[:7] >= PREV]
needs = an_cur[an_cur.status == "Needs action"]
needs_m = needs[needs.end.str[:7] == MONTH]
gpu_run = 6.81 * 24 * 30

mname = pd.Timestamp(MONTH + "-01").strftime("%B %Y")
L = []
w = L.append
w(f"# Cloud, tool, token and platform spend: {mname}")
w("")
w(f"_Synthetic data for demonstration. Prepared by FinOps. Covers AWS GovCloud, Azure Government, Google Cloud, SaaS tools and AI model APIs. "
  f"All figures are **effective (amortized) cost** after commitment discounts and credits unless noted. Billed cost (cash) was {usd(B)}._")
w("")
w("## Summary")
w("")
w(f"- **Total spend was {usd(T)}, up {usd(T - P)} ({sp(pct(T, P))}) from {pd.Timestamp(PREV + '-01'):%B}** and {usd(T - budget_total)} "
  f"({sp(pct(T, budget_total))}) against the combined monthly budget of {usd(budget_total)}.")
cms = pr.loc["cms-bfd"]
w(f"- **CMS programs are {cms_share:.0f}% of spend**, in line with CMS being Nava's largest client (73% of federal obligations). "
  f"Blue Button 2.0 ran {usd(cms.cur)} against an Open Enrollment budget of {usd(cms.budget)}, and its cost per million API calls fell.")
w(f"- **{usd(bill.get('Absorbed in fixed price (FFP)', 0))} ({bill.get('Absorbed in fixed price (FFP)', 0) / T * 100:.0f}%) sits on fixed-price orders**, where cloud overruns come out of margin. "
  f"{usd(bill.get('Billable ODC (T&M)', 0))} is on T&M orders and can be billed as other direct costs, subject to each order's ODC terms.")
w(f"- **{len(needs_m)} unplanned anomalies in {pd.Timestamp(MONTH + '-01'):%B} cost about {usd(needs_m.excess_cost.sum())} above baseline.** The largest is an untagged GPU instance in the VA dev account, which is still running "
  f"and will cost about {usd(gpu_run)} a month if left on.")
w(f"- **AI model (token) spend was {usd(tk_m.get(MONTH, 0))} ({sp(pct(tk_m.get(MONTH, 0), tk_m.get(PREV, 0)))} MoM)**, {tk_m.get(MONTH, 0) / T * 100:.0f}% of total. "
  f"Bedrock cost per 1,000 VA claims classified was {usd(cpk, 2)} ({sp(pct(cpk, cpk_p))}; October included a reprocessing spike).")
w(f"- **{cloud_tagged:.0f}% of cloud spend was allocated by tags**; {usd(unalloc)} ({unalloc / T * 100:.1f}%) could not be allocated to any project.")
w("")
w("## Company context (real public data)")
w("")
fyd = {r[0]: r[1] for r in public["fy"]}
w(f"- Federal prime obligations to Nava total **$362.4M since FY2016** (USAspending). FY2024 ${fyd['FY2024']/1e6:.1f}M, FY2025 ${fyd['FY2025']/1e6:.1f}M, "
  f"FY2026 ${fyd['FY2026']/1e6:.1f}M (down 68%, partly timing of CMS funding).")
w("- HHS is 84% of obligations and CMS alone 73%. 98% ran through Nava's GSA MAS contract or BPAs on it. VA work runs through the Aquia Nava II joint venture ($29.4M obligated).")
w("- Headcount is about 700 (Feb 2026). State work (Illinois, Massachusetts, Maryland, Minnesota, New Jersey, California) is not in USAspending.")
w("- The programs below are real Nava awards. The cloud, tool and token spend attached to them is synthetic. "
  "[USAspending recipient profile](https://www.usaspending.gov/recipient/4a5ba8be-f336-2b9d-5169-fc227f96c3de-P)")
w("")
w("## Spend by contract and billability")
w("")
w("| Program | Vehicle | Award | Pricing | Billability | Spend | vs budget |")
w("|---|---|---|---|---|---:|---:|")
for r in projects.fillna("").itertuples():
    if r.project_key not in pr.index or not r.award_id:
        continue
    x = pr.loc[r.project_key]
    w(f"| {r.project_name} | {r.contract_vehicle} | {r.award_id} | {r.pricing_type} | {r.billability} | {usd(x.cur)} | {sp(pct(x.cur, x.budget))} |")
w("")
w("| Billability | Spend | Share |")
w("|---|---:|---:|")
for kk, v in bill.sort_values(ascending=False).items():
    w(f"| {kk} | {usd(v)} | {v / T * 100:.0f}% |")
w("")
w("T&M orders can usually bill cloud and tool costs as other direct costs; fixed-price orders absorb them. State contract pricing is not public and needs confirming with contracts.")
w("")
w("## Spend by category")
w("")
w("| Category | " + f"{pd.Timestamp(PREV + '-01'):%b}" + " | " + f"{pd.Timestamp(MONTH + '-01'):%b}" + " | Change | Change % |")
w("|---|---:|---:|---:|---:|")
for k in ["Cloud", "Platform", "Token", "Tool"]:
    r = dom.loc[k]
    w(f"| {k} | {usd(r.prv)} | {usd(r.cur)} | {usd(r.cur - r.prv)} | {sp(pct(r.cur, r.prv))} |")
w(f"| **Total** | **{usd(P)}** | **{usd(T)}** | **{usd(T - P)}** | **{sp(pct(T, P))}** |")
w("")
w("Cloud is infrastructure and managed services on AWS, Azure and GCP. Platform is shared services (the AWS shared-services account, AWS Support, Datadog). "
  "Token is AI model usage (Bedrock, Azure OpenAI, Vertex AI, Anthropic and OpenAI APIs). Tool is per-seat SaaS (GitHub, Atlassian, PagerDuty).")
w("")
w("## Spend by project against budget")
w("")
w("| Project | Budget | Actual | Variance | vs budget | MoM change |")
w("|---|---:|---:|---:|---:|---:|")
for k, r in pr.iterrows():
    b = r.budget
    bs = usd(b) if pd.notna(b) else "n/a"
    vs = usd(r.cur - b) if pd.notna(b) else "n/a"
    vp = sp(pct(r.cur, b)) if pd.notna(b) else "n/a"
    flag = " ⚠" if pd.notna(b) and r.cur > b * 1.05 else ""
    w(f"| {PNAME.get(k, k)}{flag} | {bs} | {usd(r.cur)} | {vs} | {vp} | {sp(pct(r.cur, r.prv))} |")
w("")
w("Shared platform and tool costs are included in each project's actuals using the allocation rules at the end of this report. ⚠ marks projects more than 5% over budget.")
w("")
w("## What changed")
w("")
w("The largest month-over-month movements by project and service:")
w("")
w("| Project | Service | Oct | Nov | Change |")
w("|---|---|---:|---:|---:|")
for (p_, s_), r in movers.iterrows():
    w(f"| {PNAME.get(p_, p_)} | {s_} | {usd(r.prv)} | {usd(r.cur)} | {usd(r.delta)} |")
w("")
va = pr.loc["va-claims-ai"]; il = pr.loc["il-ui-portal"]; ma = pr.loc["ma-pfml"]
w(f"- **VA Disability Benefits & AI, Aquia Nava II JV ({sp(pct(va.cur, va.prv))} MoM, {sp(pct(va.cur, va.budget))} vs budget).** Claim volume grew {sp(pct(claims, claims_p))} to {claims:,.0f} claims, "
  f"which drove Textract growth. Bedrock cost was lower than October, which included the reprocessing spike. "
  f"The budget overrun and the rise in cost per claim come from the GPU instance in dev (see anomalies), not from production.")
w(f"- **CMS Blue Button 2.0 ({sp(pct(cms.cur, cms.prv))} MoM).** A full month of Medicare Open Enrollment traffic scaled Fargate, load balancer and log volume. "
  f"Cost per million API calls fell, so the scale-up was efficient.")
dm_ = pr.loc["cms-dmod"]
w(f"- **CMS DMOD 2.0 ({sp(pct(dm_.cur, dm_.budget))} vs budget) is firm fixed price.** Any overrun here reduces margin rather than being billed, "
  f"so its Glue ETL and storage growth should be reviewed with the program team.")
w(f"- **Illinois UI Claimant Portal ({sp(pct(il.cur, il.prv))} MoM, {sp(pct(il.cur, il.budget))} vs budget).** Debug logging in dev raised Log Analytics and Datadog log ingestion. "
  f"Azure OpenAI spend for the claimant assistant pilot keeps growing as adoption rises.")
w(f"- **Massachusetts PFML Claims Platform ({sp(pct(ma.cur, ma.budget))} vs budget).** Stays under budget because the SQL Database reservation bought in August "
  f"saves about {usd(ri_savings)} a month against pay-as-you-go.")
w("")
w("## Anomalies")
w("")
w("| Status | Project | Env | Service | Dates | Baseline/day | Peak/day | Excess cost | Explanation |")
w("|---|---|---|---|---|---:|---:|---:|---|")
for r in an_cur.sort_values(["status", "excess_cost"], ascending=[False, False]).itertuples():
    w(f"| {r.status} | {PNAME.get(r.project, r.project)} | {r.environment} | {r.service} | {r.start} to {r.end} | {usd(r.baseline_per_day)} | {usd(r.peak_per_day)} | {usd(r.excess_cost)} | {r.explanation} |")
w("")
w("Anomalies are flagged when daily cost exceeds 1.6x the trailing 14-day median and by more than $60 a day. An event stays open while cost remains elevated against the baseline at its start.")
w("")
w("## AI model and token spend")
w("")
w("| Provider | Model | Input tokens (M) | Output tokens (M) | Cost |")
w("|---|---|---:|---:|---:|")
for (p_, m_), r in tk_model.iterrows():
    w(f"| {p_} | {m_} | {r.x_InputTokens / 1e6:,.0f} | {r.x_OutputTokens / 1e6:,.1f} | {usd(r.EffectiveCost)} |")
w("")
w(f"- Token spend by provider: " + ", ".join(f"{k} {usd(v)}" for k, v in tk_prov.items()) + ".")
w(f"- Bedrock unit cost: {usd(cpk, 2)} per 1,000 VA claims classified (Haiku triages every claim and Sonnet handles complex ones).")
w(f"- Anthropic API (Claude Code for engineers, Nava Labs, VA evaluation harness) benefits from prompt caching: about "
  f"{tk_cur[tk_cur.ProviderName == 'Anthropic'].x_CachedTokens.sum() / max(1, tk_cur[tk_cur.ProviderName == 'Anthropic'].x_InputTokens.sum()) * 100:.0f}% of input tokens were cache reads.")
w(f"- Bedrock usage in the shared nonprod account has no tags, because on-demand model calls carry no resource tags. It is the largest part of the unallocated bucket.")
w("")
w("## Unit economics")
w("")
w("| Project | Unit | Oct | Nov | Change |")
w("|---|---|---:|---:|---:|")
for n_, u_, c_, p_ in unit:
    w(f"| {n_} | {u_} | {usd(p_, 3 if p_ < 10 else 2)} | {usd(c_, 3 if c_ < 10 else 2)} | {sp(pct(c_, p_))} |")
w("")
w("Unit cost uses fully allocated spend (direct plus shared platform and tools) divided by the program's business volume.")
w("")
w("## Commitments, credits and allocation quality")
w("")
w(f"- **AWS Compute Savings Plan:** {sp_util:.1f}% utilization, {sp_cov:.0f}% coverage of eligible EC2 usage, {usd(sp_savings)} saved this month against on-demand.")
w(f"- **Azure SQL reservation (Massachusetts PFML):** 100% utilized, {usd(ri_savings)} saved this month. Actual cost shows the {usd(14400)} purchase in August; "
  f"this report amortizes it over 12 months.")
w("- **Credits applied:** " + (", ".join(f"{k} {usd(-v)}" for k, v in credits.items()) if len(credits) else "none") + ".")
w(f"- **Allocation:** {cloud_tagged:.0f}% of cloud spend was allocated by tags, the rest by naming rules or account defaults. "
  f"{usd(unalloc)} remains unallocated after shared-cost rules:")
for (pv, acc, s_), v in un_detail.head(5).items():
    w(f"  - {pv} / {acc} / {s_}: {usd(v)}")
w("")
w("## Recommended actions")
w("")
w("| # | Action | Owner | Est. monthly impact |")
w("|---|---|---|---:|")
w(f"| 1 | Stop or schedule the g5.12xlarge GPU instance in VA dev; require project/env/team tags with an SCP or tag policy | ai-platform | {usd(gpu_run)} |")
w(f"| 2 | Turn off debug logging in IL dev and add a daily ingestion cap on the dev Log Analytics workspace | states-delivery | {usd(needs[needs.service == 'Log Analytics'].excess_cost.sum() / 13 * 30)} |")
w(f"| 3 | Route nonprod Bedrock calls through tagged application inference profiles so token spend is allocable | ai-platform | {usd(un_detail.filter(like='Bedrock').sum())} allocated |")
w(f"| 4 | Delete orphaned EBS volumes and snapshots in the nonprod account after owner confirmation | platform-eng | {usd(un_detail.filter(like='EC2').sum())} |")
w("| 5 | Add a retry cap and alert to the VA reprocessing job that looped in October | ai-platform | avoids repeat spikes |")
w("| 6 | Review Savings Plan size before CMS Open Enrollment ends Dec 7, since Fargate demand will drop | cms-delivery | protects utilization |")
w("")
w("## Method")
w("")
w("1. Native exports are loaded as delivered: AWS CUR 2.0, Azure Cost Management (EA schema 2024-08-01), GCP standard billing export, SaaS invoices, "
  "Anthropic and OpenAI usage and cost exports.")
w("2. Each is mapped to FOCUS 1.2 columns (BilledCost, EffectiveCost, ListCost, ChargeCategory, ServiceCategory and others), so every provider uses one schema.")
w("3. Direct allocation, first match wins: tag, normalized tag, naming rule, account or subscription default, otherwise Unallocated.")
w("4. Shared costs: the AWS shared-services account and Support are spread pro rata on each project's direct AWS spend; Datadog by its usage attribution "
  "(hosts, APM hosts, log GB per project tag); GitHub, Copilot and Claude Code by engineering seats; Jira and Confluence by headcount; PagerDuty by on-call users.")
w("5. The pipeline checks that allocation conserves total cost to the cent.")
(ROOT / "reports").mkdir(exist_ok=True)
(ROOT / "reports" / f"monthly_spend_report_{MONTH}.md").write_text("\n".join(L))
print("\n".join(L))
