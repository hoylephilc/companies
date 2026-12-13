#!/usr/bin/env python3
"""Governance, controls and billing build (FinOps portfolio, SYNTHETIC spend data).

Reads the curated FOCUS data and reference files produced by scripts 01-03 and builds:
  controls/       budget status and alert log (ACTUAL 50/80/100/120 %, FORECAST 100 %),
                  anomaly detection backtest (rule the IaC configures vs. when spend was found)
  billing/        cost pools for the month, T&M ODC billing backup, OLM cap check
  reconciliation/ synthetic vendor invoices + general ledger, three-way reconciliation,
                  breaks and adjusting journal entries
  governance_workbook.xlsx  everything above for Finance / Accounting
  page/page_data.json       data for the shareable page

Usage: python3 governance/scripts/05_governance_controls.py <finops_root> [YYYY-MM]
Nothing in curated/, reference/ or raw/ is modified.
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
MONTH = sys.argv[2] if len(sys.argv) > 2 else "2026-11"
GOV = ROOT / "governance"
SYN = "SYNTHETIC"

direct = pd.read_csv(ROOT / "curated/focus_unified_direct.csv", low_memory=False)
alloc = pd.read_csv(ROOT / "curated/focus_unified_allocated.csv", low_memory=False)
projects = pd.read_csv(ROOT / "reference/projects.csv")
budgets = pd.read_csv(ROOT / "reference/budgets.csv")
anoms = pd.read_csv(ROOT / "curated/anomalies.csv")
for df in (direct, alloc):
    df["day"] = pd.to_datetime(df["ChargePeriodStart"].str[:10])

P = projects.set_index("project_key")
r2 = lambda x: round(float(x), 2)

# ---------------------------------------------------------------- 1. budgets & alerts
THRESH = [("ACTUAL", 50), ("ACTUAL", 80), ("ACTUAL", 100), ("ACTUAL", 120), ("FORECASTED", 100)]
ROUTE = {50: "Project lead (email)", 80: "Project lead + FinOps (Slack #finops-alerts)",
         100: "Program director + FinOps + Finance BP", 120: "CFO delegate; change freeze on non-prod"}
log, status = [], []
for m in sorted(alloc.x_Month.unique()):
    mon = alloc[alloc.x_Month == m]
    dim = pd.Period(m).days_in_month
    for _, b in budgets[budgets.month == m].iterrows():
        rows = mon[mon.x_Project == b.project]
        if rows.empty:
            continue
        # fixed = recurring fees and invoice-sourced SaaS lines (posted once a month); accrued ratably
        is_fixed = (rows.ChargeFrequency != "Usage-Based") | rows.x_SourceSystem.str.endswith("invoice")
        fixed, usage = rows[is_fixed], rows[~is_fixed]
        fixed_total = fixed.EffectiveCost.sum()
        daily = usage.groupby("day").EffectiveCost.sum().reindex(
            pd.date_range(f"{m}-01", periods=dim), fill_value=0)
        cum = daily.cumsum() + fixed_total * pd.Series(range(1, dim + 1), index=daily.index) / dim
        fired = set()
        for i, (d, mtd) in enumerate(cum.items(), start=1):
            fc = fixed_total + daily.iloc[:i].sum() / i * dim
            for kind, pct in THRESH:
                if (kind, pct) in fired:
                    continue
                val = mtd if kind == "ACTUAL" else fc
                if i < 5 and kind == "FORECASTED":   # AWS needs ~5 weeks history; we wait 5 days for a stable run-rate
                    continue
                if val >= b.budget_usd * pct / 100:
                    fired.add((kind, pct))
                    lvl = 100 if kind == "FORECASTED" else pct
                    log.append(dict(month=m, project=b.project, alert_date=d.date().isoformat(),
                                    alert_type=kind, threshold_pct=pct, budget_usd=b.budget_usd,
                                    value_usd=r2(val), routed_to=ROUTE[lvl]))
        actual = rows.EffectiveCost.sum()
        status.append(dict(month=m, project=b.project, budget_usd=b.budget_usd, actual_usd=r2(actual),
                           pct_of_budget=round(actual / b.budget_usd * 100, 1),
                           variance_usd=r2(actual - b.budget_usd),
                           pricing_type=P.loc[b.project, "pricing_type"] if b.project in P.index else "",
                           alerts_fired=len(fired),
                           highest_alert=max([p for k, p in fired if k == "ACTUAL"], default=0)))
alert_log = pd.DataFrame(log)
budget_status = pd.DataFrame(status)
alert_log.to_csv(GOV / "controls/budget_alert_log.csv", index=False)
budget_status.to_csv(GOV / "controls/budget_status_by_month.csv", index=False)

# ---------------------------------------------------------------- 2. anomaly backtest
# Rule configured in iac/aws/anomaly_detection.tf and mirrored here for non-AWS spend:
# daily cost vs trailing 14-day median, alert when impact >= $100/day AND >= 40 %.
# Alert is delivered the day after usage (billing data lag ~24 h).
svc_map = {"Log Analytics": "Log Analytics"}
backtest = []
for _, a in anoms.iterrows():
    sel = direct[(direct.x_Project == a.project) & (direct.x_Environment == a.environment)
                 & (direct.ServiceName.str.contains(a.service.replace("Amazon ", ""), case=False, na=False))]
    s = sel.groupby("day").EffectiveCost.sum().sort_index()
    s = s.reindex(pd.date_range(s.index.min(), s.index.max()), fill_value=0)
    base = s.shift(1).rolling(14, min_periods=7).median()
    hit = s[(s - base >= 100) & ((s - base) / base.clip(lower=1) >= 0.40) & (s.index >= pd.Timestamp(a.start))]
    first = hit.index.min() if len(hit) else None
    alert_day = (first + pd.Timedelta(days=1)) if first is not None else None
    found = pd.Timestamp("2026-12-02") if a.end >= f"{MONTH}-28" else pd.Timestamp(a.end) + pd.Timedelta(days=1)
    pre = s[s.index < pd.Timestamp(a.start)].tail(14).median()
    excess_daily = (s - pre).clip(lower=0)   # fixed pre-incident baseline for the avoidable-cost estimate
    if alert_day is not None:
        avoidable = excess_daily[(excess_daily.index > alert_day) & (excess_daily.index <= pd.Timestamp(a.end))].sum()
    else:
        avoidable = 0
    backtest.append(dict(anomaly=a.explanation.split(";")[0], provider=a.provider, project=a.project,
                         environment=a.environment, service=a.service, started=a.start,
                         excess_cost_usd=a.excess_cost,
                         found_without_controls=found.date().isoformat(),
                         days_to_find_without=(found - pd.Timestamp(a.start)).days,
                         alert_with_controls=alert_day.date().isoformat() if alert_day is not None else "not detected",
                         days_to_alert_with=(alert_day - pd.Timestamp(a.start)).days if alert_day is not None else None,
                         avoidable_if_actioned_same_day_usd=r2(avoidable)))
backtest = pd.DataFrame(backtest)
backtest.to_csv(GOV / "controls/anomaly_detection_backtest.csv", index=False)

# daily series for the worked incident (GPU instance)
gpu = direct[direct.ResourceName.fillna("").str.contains("finetune")]
inc_series = (direct[(direct.SubAccountName == "nonprod-shared") & (direct.ServiceName == "Amazon EC2")
                     & (direct.day >= "2026-10-20")].groupby("day").EffectiveCost.sum())
gpu_cost = gpu[gpu.x_Month == MONTH].EffectiveCost.sum()
gpu_days = gpu[gpu.x_Month == MONTH].day.nunique()

# ---------------------------------------------------------------- 3. billing & allowability
mon = alloc[alloc.x_Month == MONTH].copy()
def pool(r):
    if r.x_Project == "Unallocated":
        return "Suspense - unallocated (resolve before invoicing)"
    if r.x_CostType.startswith("Shared"):
        return "G&A pool" if r.x_Project == "corporate" else "Overhead pool (shared platform, tools, dev AI)"
    if r.x_Project == "nava-labs":
        return "IR&D (FAR 31.205-18)"
    pt = P.loc[r.x_Project, "pricing_type"]
    if pt == "T&M":
        return "Direct - billable ODC (T&M)"
    if pt == "FFP":
        return "Direct - absorbed in fixed price (FFP)"
    return "Direct - billing hold (terms to confirm)"
mon["cost_pool"] = mon.apply(pool, axis=1)

# reasonableness exclusions (FAR 31.201-3): excess cost of open anomalies is not billed to a client
excl = []
for _, a in anoms[anoms.start.str[:7] <= MONTH].iterrows():
    if a.end[:7] < MONTH:
        continue
    excl.append(dict(project=a.project, item=a.explanation.split(";")[0],
                     amount_usd=-r2(a.excess_cost), cite="FAR 31.201-3 reasonableness",
                     treatment="Remove from client billing / job cost; absorb in Nava unbillable charge code"))
excl = pd.DataFrame(excl)

pools = mon.groupby("cost_pool").EffectiveCost.sum().round(2).reset_index()
pools.columns = ["cost_pool", "effective_cost_usd"]
pools["share_pct"] = (pools.effective_cost_usd / pools.effective_cost_usd.sum() * 100).round(1)
order = ["Direct - billable ODC (T&M)", "Direct - absorbed in fixed price (FFP)",
         "Direct - billing hold (terms to confirm)", "IR&D (FAR 31.205-18)",
         "Overhead pool (shared platform, tools, dev AI)", "G&A pool",
         "Suspense - unallocated (resolve before invoicing)"]
pools["o"] = pools.cost_pool.map({k: i for i, k in enumerate(order)})
pools = pools.sort_values("o").drop(columns="o")
pools.to_csv(GOV / f"billing/cost_pools_{MONTH}.csv", index=False)

# management view (dashboard) vs billing view by project
mgmt = mon.groupby("x_Project").EffectiveCost.sum()
dirc = mon[mon.cost_pool.str.startswith("Direct")].groupby("x_Project").EffectiveCost.sum()
views = pd.DataFrame({"management_view_usd": mgmt, "direct_cost_usd": dirc}).fillna(0).round(2)
views["indirect_share_usd"] = (views.management_view_usd - views.direct_cost_usd).round(2)
ex_by = excl.groupby("project").amount_usd.sum() if len(excl) else pd.Series(dtype=float)
views["reasonableness_exclusion_usd"] = ex_by.reindex(views.index).fillna(0)
views["pricing_type"] = [P.loc[p, "pricing_type"] if p in P.index else "" for p in views.index]
views["billing_treatment"] = [P.loc[p, "billability"] if p in P.index else "Resolve" for p in views.index]
views["billable_odc_usd"] = [r2(views.loc[p, "direct_cost_usd"] + views.loc[p, "reasonableness_exclusion_usd"])
                             if views.loc[p, "pricing_type"] == "T&M" else 0.0 for p in views.index]
views = views.reset_index().rename(columns={"index": "project", "x_Project": "project"})
views.to_csv(GOV / f"billing/management_vs_billing_view_{MONTH}.csv", index=False)
excl.to_csv(GOV / f"billing/reasonableness_exclusions_{MONTH}.csv", index=False)

# T&M ODC billing backup (invoice attachment)
tm = mon[mon.cost_pool == "Direct - billable ODC (T&M)"]
backup = (tm.groupby(["x_Project", "SubAccountName", "x_Environment", "ProviderName", "ServiceName"])
          .agg(line_items=("EffectiveCost", "size"), resources=("ResourceId", "nunique"),
               list_cost_usd=("ListCost", "sum"), billed_cost_usd=("BilledCost", "sum"),
               effective_cost_usd=("EffectiveCost", "sum")).round(2).reset_index())
backup.insert(0, "award_id", backup.x_Project.map(P.award_id))
backup.insert(1, "contract_vehicle", backup.x_Project.map(P.contract_vehicle))
backup["bill_at"] = "EffectiveCost (actual cost incurred: commitments amortized, credits applied)"
backup.to_csv(GOV / f"billing/tm_odc_billing_backup_{MONTH}.csv", index=False)

# OLM cap check, T&M GSA MAS orders (GSAM 552.238-115(d)(4): OLM <= 33.33 % of order value)
olm = []
for p in projects[projects.pricing_type == "T&M"].project_key:
    hist = alloc[(alloc.x_Project == p) & (alloc.x_CostType == "Direct")]
    six = hist.EffectiveCost.sum()
    annual = six / hist.x_Month.nunique() * 12
    order_val = P.loc[p, "public_obligated_usd"]
    olm.append(dict(project=p, award_id=P.loc[p, "award_id"], order_obligated_usd=order_val,
                    odc_jun_to_nov_usd=r2(six), odc_annualized_usd=r2(annual),
                    annualized_pct_of_order=round(annual / order_val * 100, 2),
                    cap_pct=33.33, headroom_usd=r2(order_val * 0.3333 - annual),
                    over_sat_350k_per_year=annual > 350000,
                    note="Annual cloud spend under one vendor exceeds the $350K SAT: confirm three-quote or approved-purchasing-system coverage"
                    if annual > 350000 else "Under SAT for a single year; track cumulative vendor spend across the period of performance"))
olm = pd.DataFrame(olm)
olm.to_csv(GOV / "billing/olm_cap_check.csv", index=False)

# ---------------------------------------------------------------- 4. reconciliation
nd = direct[direct.x_Month == MONTH].copy()
inv_no = {"AWS": "GOV2026110417", "Microsoft": "E0700-2026-11-4471", "Google Cloud": "GCP-3301-2611",
          "Anthropic": "ANT-INV-2611-0187", "OpenAI": "OAI-2611-0042",
          "GitHub": "GH-2026-11-88123", "Datadog": "DD-2026-11-4410",
          "Atlassian": "AT-2026-11-5521", "PagerDuty": "PD-2026-11-0091"}
usage_src = {"AWS": "CUR 2.0 (Data Exports)", "Microsoft": "Cost Management export (EA)",
             "Google Cloud": "BigQuery billing export", "Anthropic": "Console usage & cost export",
             "OpenAI": "Organization costs export", "GitHub": "Seat + Actions usage report",
             "Datadog": "Usage attribution", "Atlassian": "IdP active users (Okta)", "PagerDuty": "Seat report"}
inv_rows = []
for v, g in nd.groupby("InvoiceIssuerName"):
    inv_rows.append(dict(vendor=v, invoice_id=inv_no.get(v, ""), invoice_date="2026-12-01" if v not in ("AWS",) else "2026-12-02",
                         period=MONTH, invoice_total_usd=r2(g.BilledCost.sum()),
                         received_by_close=v != "OpenAI", source=SYN))
invoices = pd.DataFrame(inv_rows)
invoices.to_csv(GOV / f"reconciliation/vendor_invoices_{MONTH}.csv", index=False)
INV = invoices.set_index("vendor").invoice_total_usd

ACCT = {"5200": "Direct ODC - cloud hosting", "5210": "Direct ODC - AI model usage",
        "6300": "Overhead - software & SaaS tools", "6310": "Overhead - shared cloud platform",
        "6320": "Overhead - AI developer tools", "6400": "Overhead - training & conferences",
        "7300": "G&A - corporate IT", "7400": "IR&D - cloud & AI", "7900": "Unallowable - segregated (FAR 31.201-6)",
        "1950": "Suspense - unallocated technology spend", "2100": "Accounts payable", "2150": "Accrued liabilities"}
def acct_for(project, domain, cost_type):
    if project == "Unallocated":   # SaaS seats and shared platform are overhead by policy, not suspense
        return {"Tool": "6300", "Platform": "6310"}.get(domain, "1950")
    if project == "nava-labs":
        return "7400"
    if project == "corporate":
        return "7300"
    if project == "shared-platform" or cost_type.startswith("Shared"):
        return {"Tool": "6300", "Token": "6320"}.get(domain, "6310")
    return "5210" if domain == "Token" else "5200"
charge = lambda p, dom="": ("SHARED-PLATFORM.IND" if dom in ("Tool", "Platform") else "SUSP") if p == "Unallocated" else f"{p.upper()}.ODC" if p in P.index and P.loc[p, "cost_treatment"].startswith("Direct") else f"{p.upper()}.IND"

gl, jn = [], 0
def post(journal, date, vendor, inv, account, cc, amount, memo, source):
    gl.append(dict(journal_id=journal, posting_date=date, period=MONTH, vendor=vendor, invoice_id=inv,
                   account=account, account_name=ACCT[account], charge_code=cc, amount_usd=r2(amount),
                   memo=memo, source=source))

# Standard postings: invoice distributed by FinOps cost-distribution file (direct view)
for v, g in nd.groupby("InvoiceIssuerName"):
    if v == "OpenAI":
        continue   # BREAK R6: invoice not received by close, nothing posted
    if v == "AWS":
        # BREAK R1: AWS posted as a Nov 30 accrual from Cost Explorer, which lags ~24 h (Nov 30 usage missing)
        g = g[g.day < pd.Timestamp(f"{MONTH}-30")]
        jid, date, src = "ACC-1130-AWS", f"{MONTH}-30", "Month-end accrual (Cost Explorer estimate)"
    else:
        jid, date, src = f"AP-{inv_no[v]}", "2026-12-03", "AP invoice + FinOps distribution file"
    if v == "Google Cloud":
        g = g[g.ChargeCategory != "Credit"]   # BREAK R4: credit memo not posted
    gg = g.copy()
    if v == "Microsoft":
        gg.loc[gg.SubAccountName == "MA-PFML-NonProd", "x_Project"] = "il-ui-portal"   # BREAK R2: miscoded
    if v == "Anthropic":   # eng-productivity is overhead (6320) by policy; BREAK R5: other workspaces coded there too
        gg["x_Project"] = "shared-platform"; gg["x_CostType"] = "Shared"
    for (p, dom, ct), s in gg.groupby(["x_Project", "x_SpendDomain", "x_CostType"]).BilledCost:
        post(jid, date, v, inv_no.get(v, ""), acct_for(p, dom, ct), charge(p, dom), s.sum(),
             f"{v} {MONTH} {dom.lower()}", src)
    if v == "GitHub":   # BREAK R3: duplicate AP entry (keyed twice: invoice email + vendor portal upload)
        for (p, dom, ct), s in gg.groupby(["x_Project", "x_SpendDomain", "x_CostType"]).BilledCost:
            post("AP-GH-2026-11-88123-DUP", "2026-12-04", v, inv_no[v], acct_for(p, dom, ct), charge(p, dom), s.sum(),
                 f"{v} {MONTH} {dom.lower()} (duplicate entry)", "AP invoice (vendor portal upload)")
# BREAK R8: corporate card charge coded to the Datadog software account
post("CC-2611-0419", "2026-11-21", "Datadog", "", "6300", "SHARED-PLATFORM.IND", 2400.00,
     "Datadog DASH 2026 registrations x2", "Corporate card feed")
post("CC-2611-0419", "2026-11-21", "Datadog", "", "6300", "SHARED-PLATFORM.IND", 612.40,
     "Vendor dinner during DASH, 6 attendees", "Corporate card feed")
GL = pd.DataFrame(gl)
GL["source_flag"] = SYN
GL.to_csv(GOV / f"reconciliation/general_ledger_{MONTH}.csv", index=False)

# usage-side totals (what the provider's usage data says)
USAGE = nd.groupby("InvoiceIssuerName").BilledCost.sum()
idp_active = 688   # synthetic Okta export: active Atlassian users at month end
atl_seats = 706

# adjusting journal entries
aws_lag = nd[(nd.InvoiceIssuerName == "AWS") & (nd.day == pd.Timestamp(f"{MONTH}-30"))]
ms_mis = nd[(nd.InvoiceIssuerName == "Microsoft") & (nd.SubAccountName == "MA-PFML-NonProd")].BilledCost.sum()
gcp_cr = nd[(nd.InvoiceIssuerName == "Google Cloud") & (nd.ChargeCategory == "Credit")].BilledCost.sum()
ant = nd[nd.InvoiceIssuerName == "Anthropic"]
ant_va = ant[ant.SubAccountName == "va-claims-ai-eval"].BilledCost.sum()
ant_labs = ant[ant.SubAccountName == "nava-labs-rnd"].BilledCost.sum()
oai = nd[nd.InvoiceIssuerName == "OpenAI"]
gh_total = INV["GitHub"]
breaks = [
    dict(id="R1", vendor="AWS", type="Timing (accrual vs final invoice)", amount_usd=r2(aws_lag.BilledCost.sum()),
         found_by="GL vs invoice", root_cause="Nov 30 accrual used Cost Explorer, which lags ~24 h; final invoice GOV2026110417 includes Nov 30 usage.",
         resolution="True-up accrual to invoice in December; FinOps accrual now uses CUR through Nov 30 + 1-day run-rate.",
         billing_impact="T&M ODC must be invoiced from the final AWS invoice / CUR, not the accrual.", owner="Accounting (AP) with FinOps"),
    dict(id="R2", vendor="Microsoft", type="Charge-code miscoding", amount_usd=r2(ms_mis),
         found_by="GL by charge code vs usage by subscription", root_cause="MA-PFML-NonProd subscription mapped to IL UI charge code in the distribution file after a subscription rename.",
         resolution="Reclass IL-UI-PORTAL.ODC to MA-PFML.ODC; lock the subscription-to-charge-code map in reference/account_map.csv with change approval.",
         billing_impact="Would have billed one state client for another state's cloud spend.", owner="FinOps"),
    dict(id="R3", vendor="GitHub", type="Duplicate payable", amount_usd=r2(gh_total),
         found_by="GL vs invoice (GL = 2x invoice)", root_cause="Invoice keyed twice: once from the emailed PDF, once from the vendor portal upload.",
         resolution="Void duplicate AP-GH-2026-11-88123-DUP before the payment run; turn on duplicate invoice-number check in AP.",
         billing_impact="None to clients (overhead), but overstated overhead pool and a duplicate payment risk.", owner="Accounting (AP)"),
    dict(id="R4", vendor="Google Cloud", type="Credit not posted", amount_usd=r2(gcp_cr),
         found_by="Usage net of credits vs GL gross", root_cause="Sustained-use discount arrives as a credit line; AP posted gross charges only.",
         resolution="Post credit to IR&D (7400) against NAVA-LABS.IND.",
         billing_impact="None (IR&D), but credits on client accounts must be passed through (FAR 31.201-5).", owner="Accounting with FinOps"),
    dict(id="R5", vendor="Anthropic", type="Cost-pool misclassification", amount_usd=r2(ant_va + ant_labs),
         found_by="Usage by workspace vs GL account", root_cause="Whole invoice paid on corporate card and coded to overhead AI developer tools (6320).",
         resolution=f"Reclass va-claims-ai-eval workspace (${ant_va:,.2f}) to 5210 VA-CLAIMS-AI.ODC and nava-labs-rnd (${ant_labs:,.2f}) to 7400 IR&D.",
         billing_impact="Client-specific evaluation tokens were sitting in overhead; IR&D was understated (affects the IR&D ceiling / disclosure).", owner="FinOps"),
    dict(id="R6", vendor="OpenAI", type="Unrecorded liability", amount_usd=r2(oai.BilledCost.sum()),
         found_by="Usage export with no GL entry", root_cause="Usage-based invoice not received by close.",
         resolution="Accrue from the organization costs export; reverse on invoice receipt.",
         billing_impact="Includes MA PFML policy-search POC tokens: hold until state terms confirmed.", owner="Accounting with FinOps"),
    dict(id="R7", vendor="Atlassian", type="Usage vs invoice (licence true-up)", amount_usd=r2((atl_seats - idp_active) * (13.53 + 10.44)),
         found_by="Invoice seats vs IdP active users", root_cause=f"{atl_seats} seats billed vs {idp_active} active users; offboarded staff not deprovisioned.",
         resolution="Remove 18 seats before the next billing date; add IdP-driven deprovisioning. Monthly saving shown.",
         billing_impact="None this month (invoice is correct); recurring overhead waste.", owner="IT with FinOps"),
    dict(id="R8", vendor="Datadog", type="Non-invoice spend in vendor account + unallowable", amount_usd=3012.40,
         found_by="GL vs invoice (GL > invoice)", root_cause="Corporate card charges for DASH conference posted to the Datadog software account.",
         resolution="Reclass $2,400.00 registrations to 6400 training & conferences (FAR 31.205-43/44); $612.40 vendor dinner to 7900 unallowable entertainment (FAR 31.205-14).",
         billing_impact="Unallowable cost must be excluded from indirect rates and any billing (FAR 31.201-6).", owner="Accounting"),
]
BR = pd.DataFrame(breaks)
BR.to_csv(GOV / f"reconciliation/breaks_{MONTH}.csv", index=False)

aje = []
def adj(jid, acct, cc, amt, memo, brk):
    aje.append(dict(journal_id=jid, posting_date="2026-12-08", account=acct, account_name=ACCT[acct],
                    charge_code=cc, amount_usd=r2(amt), memo=memo, resolves=brk))
for (p, dom, ct), s in aws_lag.groupby(["x_Project", "x_SpendDomain", "x_CostType"]).BilledCost:
    adj("AJE-01", acct_for(p, dom, ct), charge(p, dom), s.sum(), "AWS accrual true-up to final invoice", "R1")
adj("AJE-02", "5200", "IL-UI-PORTAL.ODC", -ms_mis, "Reclass MA-PFML-NonProd out of IL UI", "R2")
adj("AJE-02", "5200", "MA-PFML.ODC", ms_mis, "Reclass MA-PFML-NonProd to MA PFML", "R2")
for r in [x for x in gl if x["journal_id"] == "AP-GH-2026-11-88123-DUP"]:
    adj("AJE-03", r["account"], r["charge_code"], -r["amount_usd"], "Void duplicate GitHub invoice", "R3")
adj("AJE-04", "7400", "NAVA-LABS.IND", gcp_cr, "Post GCP sustained-use credit", "R4")
adj("AJE-05", "6320", "SHARED-PLATFORM.IND", -(ant_va + ant_labs), "Reclass Anthropic workspaces out of overhead", "R5")
adj("AJE-05", "5210", "VA-CLAIMS-AI.ODC", ant_va, "va-claims-ai-eval workspace tokens", "R5")
adj("AJE-05", "7400", "NAVA-LABS.IND", ant_labs, "nava-labs-rnd workspace tokens", "R5")
for (p, dom, ct), s in oai.groupby(["x_Project", "x_SpendDomain", "x_CostType"]).BilledCost:
    adj("AJE-06", acct_for(p, dom, ct), charge(p, dom), s.sum(), "Accrue OpenAI usage (invoice not received)", "R6")
adj("AJE-08", "6300", "SHARED-PLATFORM.IND", -3012.40, "Move DASH card charges out of software", "R8")
adj("AJE-08", "6400", "SHARED-PLATFORM.IND", 2400.00, "DASH registrations", "R8")
adj("AJE-08", "7900", "UNALLOWABLE", 612.40, "Vendor dinner, entertainment (FAR 31.205-14)", "R8")
AJE = pd.DataFrame(aje)
AJE.to_csv(GOV / f"reconciliation/adjusting_entries_{MONTH}.csv", index=False)

# three-way reconciliation summary
glv = GL.groupby("vendor").amount_usd.sum()
ajv = {}
for r in aje:
    v = {"R1": "AWS", "R2": "Microsoft", "R3": "GitHub", "R4": "Google Cloud", "R5": "Anthropic",
         "R6": "OpenAI", "R8": "Datadog"}[r["resolves"]]
    ajv[v] = ajv.get(v, 0) + r["amount_usd"]
# R8 reclasses stay inside 'Datadog' vendor activity but leave the software account: count only 6300 change vs invoice
recon = []
for v in invoices.vendor:
    u, i, g = USAGE.get(v, 0), INV[v], glv.get(v, 0)
    adjusted = g + ajv.get(v, 0)
    if v == "Datadog":
        adjusted = g - 3012.40   # card charges reclassed off the vendor's software account
    ids = ",".join(BR[BR.vendor == v].id)
    usage_qty_break = v == "Atlassian"
    recon.append(dict(vendor=v, usage_source=usage_src.get(v, ""), usage_total_usd=r2(u),
                      invoice_id=inv_no.get(v, ""), invoice_total_usd=r2(i), gl_before_usd=r2(g),
                      usage_vs_invoice_usd=r2(i - u), gl_vs_invoice_before_usd=r2(g - i),
                      adjustments_usd=r2(adjusted - g), gl_after_usd=r2(adjusted),
                      gl_vs_invoice_after_usd=r2(adjusted - i), breaks=ids,
                      status="Tied" if not ids else ("Tied after adjustments" if abs(adjusted - i) < 0.05 and not usage_qty_break
                                                     else "Dollars tie; quantity break open" if usage_qty_break else "Open")))
RECON = pd.DataFrame(recon)
RECON.to_csv(GOV / f"reconciliation/three_way_reconciliation_{MONTH}.csv", index=False)

# ---------------------------------------------------------------- 5. workbook
allow = pd.read_csv(GOV / "billing/allowability_matrix.csv")
raci = pd.read_csv(GOV / "process/raci.csv")
catalog = pd.read_csv(GOV / "process/approved_service_catalog.csv")
with pd.ExcelWriter(GOV / "governance_workbook.xlsx", engine="openpyxl") as xw:
    pd.DataFrame({"About": [
        "FinOps governance, controls and billing workbook. SYNTHETIC spend, GL and invoices; real Nava programs and award ids from USAspending.",
        f"Report month {MONTH}. Built by governance/scripts/05_governance_controls.py from curated/ FOCUS data.",
        "Tabs: Budget status, Alert log, Anomaly backtest, Cost pools, Mgmt vs billing view, T&M ODC backup, OLM cap, Allowability, Recon, Breaks, AJEs, GL, Invoices, RACI, Service catalog."]}
    ).to_excel(xw, sheet_name="README", index=False)
    for name, df in [("Budget status", budget_status), ("Alert log", alert_log), ("Anomaly backtest", backtest),
                     ("Cost pools", pools), ("Mgmt vs billing view", views), ("T&M ODC backup", backup),
                     ("OLM cap", olm), ("Allowability", allow), ("Recon", RECON), ("Breaks", BR),
                     ("AJEs", AJE), ("GL", GL), ("Invoices", invoices), ("RACI", raci), ("Service catalog", catalog)]:
        df.to_excel(xw, sheet_name=name, index=False)
    for ws in xw.book.worksheets:
        for col in ws.columns:
            w = max(len(str(c.value or "")) for c in col[:60])
            ws.column_dimensions[col[0].column_letter].width = min(max(10, w + 2), 60)
        ws.freeze_panes = "A2"

# ---------------------------------------------------------------- 6. page data
nov_status = budget_status[budget_status.month == MONTH]
page = dict(
    month=MONTH,
    total=r2(mon.EffectiveCost.sum()),
    budget=nov_status[["project", "budget_usd", "actual_usd", "pct_of_budget", "pricing_type", "highest_alert"]].to_dict("records"),
    alerts=alert_log[alert_log.month == MONTH].sort_values("alert_date").to_dict("records"),
    alerts_total=int((alert_log.month == MONTH).sum()),
    backtest=backtest.to_dict("records"),
    incident=dict(series=[[d.date().isoformat(), r2(v)] for d, v in inc_series.items()],
                  gpu_cost=r2(gpu_cost), gpu_days=int(gpu_days)),
    pools=pools.to_dict("records"),
    views=views.to_dict("records"),
    excl=excl.to_dict("records"),
    olm=olm.to_dict("records"),
    recon=RECON.to_dict("records"),
    breaks=BR.to_dict("records"),
    gl_lines=len(GL), aje_lines=len(AJE),
)
(GOV / "page/page_data.json").write_text(json.dumps(page, indent=1, default=str))
print(json.dumps({k: page[k] for k in ("total", "alerts_total")}, indent=1))
print(pools.to_string()); print(RECON.to_string()); print(backtest.to_string()); print(views.to_string()); print(olm.to_string())
