#!/usr/bin/env python3
"""Budgeting, forecasting and cost-optimization model (synthetic spend, real Nava programs).

Reads the curated FOCUS data and reference files built by scripts 01-03 and writes:
  forecasting/inputs/   fy27_budget_plan.csv, roadmap_drivers.csv, savings_new_opportunities.csv,
                        risk_register_inputs.csv, odc_ceilings.csv   (synthetic assumptions, editable)
  forecasting/output/   forecast_monthly.csv, contract_budget_to_actual.csv, odc_ceiling_runway.csv,
                        roadmap_projection.csv, risk_register.csv, savings_backlog.csv,
                        early_warning_flags.csv, forecast_data.json
Usage: python3 forecasting/build_forecast.py /mnt/project-files/finops
"""
import csv, json, math, sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
CUR, REF, PUB = ROOT / "curated", ROOT / "reference", ROOT / "public_data"
OUT = ROOT / "forecasting" / "output"
INP = ROOT / "forecasting" / "inputs"
OUT.mkdir(parents=True, exist_ok=True); INP.mkdir(parents=True, exist_ok=True)

AS_OF = "2026-11"
ACT_MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
FC_MONTHS = ["2026-12"] + [f"2027-{m:02d}" for m in range(1, 13)]
FY27 = ["2026-10", "2026-11", "2026-12"] + [f"2027-{m:02d}" for m in range(1, 10)]
CATS = ["Cloud", "Platform", "Token", "Tool"]


def rd(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def wr(p, rows, cols=None):
    cols = cols or list(rows[0].keys())
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


def mi(m):  # month index from 2026-12 = 0
    y, mo = map(int, m.split("-"))
    return (y - 2026) * 12 + mo - 12


def r0(x):
    return round(x, 2)


projects = {p["project_key"]: p for p in rd(REF / "projects.csv")}
PROJ = list(projects) + ["Unallocated"]
NAMES = {k: v["project_name"] for k, v in projects.items()}
NAMES["Unallocated"] = "Unallocated (to be assigned)"
SHORT = {"cms-bfd": "CMS Blue Button / BFD", "cms-ab2d": "CMS AB2D", "cms-dmod": "CMS DMOD 2.0",
         "hhs-grants": "Simpler Grants.gov", "va-claims-ai": "VA Claims AI (JV)", "il-ui-portal": "Illinois UI",
         "ma-pfml": "Massachusetts PFML", "shared-platform": "Shared platform", "nava-labs": "Nava Labs",
         "corporate": "Corporate IT", "Unallocated": "Unallocated"}

# ---------- actuals (allocated, fully burdened) ----------
act = defaultdict(float)  # (proj, cat, month) -> $
for r in rd(CUR / "monthly_summary_by_project.csv"):
    for m in ACT_MONTHS:
        if r.get(m):
            act[(r["x_Project"], r["x_SpendDomain"], m)] += float(r[m])

# direct ODC (cloud + token directly tagged to the project, no shared allocation, no seats)
direct = defaultdict(float)
with open(CUR / "focus_unified_direct.csv", newline="") as f:
    for r in csv.DictReader(f):
        if r["x_SpendDomain"] in ("Cloud", "Token"):
            direct[(r["x_Project"], r["x_Month"])] += float(r["EffectiveCost"] or 0)

budget_hist = defaultdict(float)
for r in rd(REF / "budgets.csv"):
    budget_hist[(r["project"], r["month"])] = float(r["budget_usd"])

anoms = rd(CUR / "anomalies.csv")
tracker = rd(CUR / "optimization_tracker.csv")
realized = rd(CUR / "savings_realized_monthly.csv")
backtest = rd(CUR / "forecast_backtest.csv")
awards = {r["award_id"]: r for r in rd(PUB / "nava_federal_prime_awards.csv")}
metrics = defaultdict(dict)
for r in rd(REF / "business_metrics.csv"):
    metrics[r["project"]][r["month"]] = float(r["value"])

# ---------- 1. run-rate baseline ----------
# Nov level, with the excess of open anomalies removed (they are modelled separately).
nov_anom_excess = defaultdict(float)
for a in anoms:
    if a["status"] == "Needs action" and a["end"] >= "2026-11-01" and a["start"] <= "2026-11-30":
        nov_anom_excess[(a["project"], "Cloud" if a["service"] != "Amazon Bedrock" else "Token")] += float(a["excess_cost"])
level = {}
for p in PROJ:
    for c in CATS:
        v = act.get((p, c, AS_OF), 0.0) - nov_anom_excess.get((p, c), 0.0)
        if v:
            level[(p, c)] = v


def token_growth(p):
    """Observed monthly growth of token spend Aug->Nov, clipped to 0-3% (organic AI adoption)."""
    a0, a1 = act.get((p, "Token", "2026-08"), 0), act.get((p, "Token", "2026-11"), 0)
    if a0 <= 0 or a1 <= 0:
        return 0.0
    return max(0.0, min(0.03, (a1 / a0) ** (1 / 3) - 1))


TG = {p: token_growth(p) for p in PROJ}
TG["nava-labs"] = 0.0      # handled by its own roadmap driver
TG["va-claims-ai"] = 0.0   # handled by the claims-volume driver

# ---------- 2. roadmap and usage drivers (synthetic) ----------
bfd_oe = {"Cloud": act[("cms-bfd", "Cloud", "2026-11")] - act[("cms-bfd", "Cloud", "2026-09")],
          "Platform": act[("cms-bfd", "Platform", "2026-11")] - act[("cms-bfd", "Platform", "2026-09")]}
va_claims_nov = metrics["va-claims-ai"]["2026-11"]
va_unit = (direct[("va-claims-ai", "2026-11")] - 4086.0 - 10240 + 10240) / va_claims_nov  # placeholder, refined below
# variable VA cost per claim = Bedrock + Textract + token, from direct spend (GPU anomaly excluded)
va_var_nov = 0.0
with open(CUR / "focus_unified_direct.csv", newline="") as f:
    for r in csv.DictReader(f):
        if r["x_Project"] == "va-claims-ai" and r["x_Month"] == AS_OF and r["ServiceName"] in (
                "Amazon Bedrock", "Amazon Textract", "Claude API"):
            va_var_nov += float(r["EffectiveCost"] or 0)
va_unit = va_var_nov / va_claims_nov
ma_tool_share = {p: act.get((p, "Tool", AS_OF), 0) for p in PROJ}
tool_tot = sum(ma_tool_share.values())
plat_share = {p: act.get((p, "Platform", AS_OF), 0) for p in PROJ if p != "Unallocated"}
plat_tot = sum(plat_share.values())


def ramp(m, start, full, peak=1.0):
    """0 before start, linear to peak by month `full`."""
    i, s, fu = mi(m), mi(start), mi(full)
    if i < s:
        return 0.0
    if i >= fu:
        return peak
    return peak * (i - s + 1) / (fu - s + 1)


roadmap = []  # each: id, project, category, title, driver, assumption, in_budget, confidence, series{m:$}


def add(rid, proj, cat, title, driver, assumption, in_budget, conf, fn, owner):
    roadmap.append(dict(id=rid, project=proj, category=cat, title=title, driver=driver, assumption=assumption,
                        in_budget=in_budget, confidence=conf, owner=owner,
                        series={m: r0(fn(m)) for m in FC_MONTHS}))


def va_vol(m):
    # 86K claims/month in Nov -> 160K by Jun 2027 (national rollout), +1% a month after
    i = mi(m)
    if i < 1:
        return va_claims_nov * 1.03
    if i <= 6:
        return va_claims_nov + (160000 - va_claims_nov) * i / 6
    return 160000 * 1.01 ** (i - 6)


add("RM-01", "va-claims-ai", "Token", "VA claims AI national rollout",
    "Claims classified per month", f"{va_claims_nov:,.0f} in Nov to 160,000 by Jun 2027 at ${va_unit:.4f} variable cost per claim (Bedrock, Textract, Claude)",
    "Partly (budget +$1,500/mo from Apr)", "Medium", lambda m: (va_vol(m) - va_claims_nov) * va_unit, "ai-platform")
add("RM-02", "va-claims-ai", "Cloud", "VA prod EKS capacity for rollout", "Prod node count",
    "+4 m6i.2xlarge nodes from Mar 2027 (GovCloud on-demand $0.484/hr)", "No", "Medium",
    lambda m: 4 * 0.484 * 730 if mi(m) >= 3 else 0, "ai-platform")
add("RM-03", "va-claims-ai", "Cloud", "Scheduled model fine-tune runs (planned GPU)", "GPU hours",
    "200 g5.12xlarge hours a month Feb-Apr 2027 at $6.81/hr, stopped between runs", "No", "High",
    lambda m: 200 * 6.81 if 2 <= mi(m) <= 4 else 0, "ai-platform")
for cat, v in bfd_oe.items():
    add(f"RM-04{cat[0]}", "cms-bfd", cat, f"Medicare Open Enrollment scale-down ({cat.lower()})", "Seasonal API traffic",
        f"Oct-Nov uplift of ${sum(bfd_oe.values()):,.0f}/mo (cloud and platform) ends Dec 7; returns Oct-Dec 2027", "Yes (budget drops to $23.0K in Jan)", "High",
        lambda m, v=v: -v * (0.75 if m in ("2026-12", "2027-12") else 0 if m in ("2027-10", "2027-11") else 1.0), "cms-delivery")
add("RM-05", "cms-bfd", "Cloud", "Bulk FHIR export v3 launch", "API calls (millions/mo)",
    "+30% API calls from Apr 2027; Fargate scales at 0.7x elasticity on $5.8K prod Fargate", "No", "Medium",
    lambda m: 5752 * 0.30 * 0.7 * ramp(m, "2027-04", "2027-05"), "cms-delivery")
add("RM-06", "cms-ab2d", "Cloud", "Part D sponsor data growth (option year 2027)", "Claims records stored",
    "+3.5 TB a month into Intelligent-Tiering (blended $0.022/GB-mo) plus 0.6%/mo compute growth", "Yes", "High",
    lambda m: (mi(m) + 1) * 3500 * 0.022 + level[("cms-ab2d", "Cloud")] * ((1.006) ** (mi(m) + 1) - 1), "cms-delivery")
add("RM-07", "cms-dmod", "Cloud", "DMOD data lake migration: dual-running", "Parallel environments",
    "Legacy and new pipelines run side by side Feb-Apr 2027 (+60% DMOD cloud)", "Partly (budget +$2.5K Feb-Apr)", "Medium",
    lambda m: level[("cms-dmod", "Cloud")] * 0.60 if 2 <= mi(m) <= 4 else 0, "cms-delivery")
add("RM-08", "cms-dmod", "Cloud", "DMOD legacy decommission", "Retired legacy Redshift/EC2",
    "-15% DMOD cloud from May 2027 once cut-over is signed off", "No", "Medium",
    lambda m: -level[("cms-dmod", "Cloud")] * 0.15 if mi(m) >= 5 else 0, "cms-delivery")
add("RM-09", "hhs-grants", "Cloud", "Simpler Grants full application launch", "Applicant sessions",
    "Traffic 2.5x from Mar 2027: Fargate tasks and an RDS read replica (+$2.6K/mo at full ramp)", "Yes (+$2.0K/mo from Mar)", "Medium",
    lambda m: 2600 * ramp(m, "2027-03", "2027-04"), "civic-grants")
add("RM-10", "il-ui-portal", "Cloud", "Illinois UI winter claims surge", "UI claims filed",
    "Claims 63K to 95K in Jan; elastic prod tier scales (+$2.2K Jan, +$1.8K Feb, +$0.6K Mar)", "Yes (+$2.0K Jan-Feb)", "High",
    lambda m: {"2027-01": 2200, "2027-02": 1800, "2027-03": 600}.get(m, 0), "states-delivery")
add("RM-11", "ma-pfml", "Token", "MA PFML policy search to production", "Staff search queries",
    "POC moves to prod in May 2027: Azure OpenAI +$900/mo, AI Search +$300/mo", "No", "Low",
    lambda m: 1200 * ramp(m, "2027-05", "2027-06"), "states-delivery")
labs_tok = level[("nava-labs", "Token")]
add("RM-12", "nava-labs", "Token", "Nava Labs agent evaluation program", "Eval runs per month",
    "Grant-funded eval program grows token use 5% a month (observed Aug-Nov: ~8%)", "No (grant cap $6.0K/mo)", "Medium",
    lambda m: labs_tok * (1.05 ** (mi(m) + 1) - 1), "nava-labs")
seats_add = 560 - 384
for p in PROJ:
    if ma_tool_share.get(p):
        add(f"RM-13-{p}", p, "Tool", "GitHub Copilot to all engineers", "Copilot seats",
            f"384 to 560 seats from Jan 2027 at $19/seat (${seats_add*19:,.0f}/mo), split by engineering seats", "No", "High",
            lambda m, p=p: seats_add * 19 * ma_tool_share[p] / tool_tot if mi(m) >= 1 else 0, "platform-eng")
dd_month = 7469.0  # Datadog invoices Nov (Platform)
for p in plat_share:
    add(f"RM-14-{p}", p, "Platform", "Datadog renewal price uplift", "Contract renewal",
        "Renewal Mar 2027 at +10% (budget assumed +5%)", "Partly (+5%)", "High",
        lambda m, p=p: dd_month * 0.10 * plat_share[p] / plat_tot if mi(m) >= 3 else 0, "platform-eng")
for p in PROJ:
    if ma_tool_share.get(p):
        add(f"RM-15-{p}", p, "Tool", "Atlassian renewal (Jira, Confluence Premium)", "Contract renewal",
            "Feb 2027 renewal at +7% on $16.9K/mo", "Yes", "High",
            lambda m, p=p: 16923 * 0.07 * ma_tool_share[p] / tool_tot if mi(m) >= 2 else 0, "corporate")

# ---------- 3. open anomalies (status quo until the tracked fix lands) ----------
anom_items = []
for a in anoms:
    if a["status"] != "Needs action" or a["end"] < "2026-11-30":
        continue
    per_day = float(a["peak_per_day"]) - float(a["baseline_per_day"])
    anom_items.append(dict(project=a["project"], service=a["service"], per_day=per_day,
                           fix_base="2026-12", fix_high="2027-02", explanation=a["explanation"]))


def anom_cost(m, fix_by):
    tot = defaultdict(float)
    for a in anom_items:
        fixm = a[fix_by]
        if mi(m) < mi(fixm):
            tot[a["project"]] += a["per_day"] * 30.4
        elif m == fixm:
            tot[a["project"]] += a["per_day"] * 15  # fixed mid-month
    return tot


# ---------- 4. savings backlog (tracker items + new opportunities) ----------
new_ops = [
    # id, title, project, team, lever, est_monthly, effort(1-3), confidence, start, beneficiary-override, evidence
    ("SB-01", "Auto-pause or schedule Azure SQL in IL dev/staging and MA dev (serverless tier)", "il-ui-portal", "states-delivery", "Idle resources", 1570, 1, 0.8, "2027-01",
     "3 General Purpose dev/staging databases at $874/mo each run 24x7 (Nov FOCUS)"),
    ("SB-02", "Nights-and-weekends schedule for AWS staging and dev Fargate services", "cms-ab2d", "cms-delivery", "Idle resources", 1200, 1, 0.8, "2027-01",
     "AB2D, BFD, DMOD and HHS staging/dev Fargate is about $2.2K/mo, running 168 h/wk"),
    ("SB-03", "Rightsize BFD and AB2D RDS Multi-AZ from r6i.4xlarge to r6i.2xlarge", "cms-bfd", "cms-delivery", "Rightsizing", 2909, 2, 0.6, "2027-02",
     "Two r6i.4xlarge Multi-AZ at $2,909/mo each; p95 CPU 24% (synthetic CloudWatch); test after Open Enrollment"),
    ("SB-04", "1-year Compute Savings Plan for steady prod Fargate (BFD, DMOD, HHS)", "cms-bfd", "platform-eng", "Commitment", 1700, 1, 0.9, "2027-01",
     "About $12K/mo steady on-demand Fargate; cover 70% at ~20% discount. Exclude AB2D until its option year is exercised"),
    ("SB-05", "1-year reserved capacity for Illinois UI prod Azure SQL", "il-ui-portal", "states-delivery", "Commitment", 1150, 1, 0.7, "2027-02",
     "$3.5K/mo pay-as-you-go General Purpose; ~33% reservation discount. Check state contract term first"),
    ("SB-06", "S3 Intelligent-Tiering for DMOD, VA evidence and HHS buckets", "cms-dmod", "cms-delivery", "Storage tiering", 750, 1, 0.8, "2027-01",
     "55 TB in S3 Standard ($2.1K/mo); same lever already realized on AB2D (OPT-03, 91% of estimate)"),
    ("SB-07", "CloudWatch Logs Infrequent Access class for audit-only log groups", "cms-bfd", "platform-eng", "Usage change", 1000, 2, 0.6, "2027-02",
     "$4.2K/mo CloudWatch Logs ingestion across CMS, HHS, VA; IA class is half price for logs that need no live queries"),
    ("SB-08", "Claude Code model policy: Sonnet default, Opus by exception, cache repo context", "shared-platform", "platform-eng", "Usage change", 900, 1, 0.6, "2027-01",
     "Engineering-productivity workspace spent $2.7K on Opus and $4.8K on Sonnet in Nov"),
    ("SB-09", "Batch API for Nava Labs Gemini and Claude eval runs (50% batch discount)", "nava-labs", "nava-labs", "Usage change", 920, 1, 0.7, "2027-01",
     "Gemini 2.5 Pro $3.1K/mo, mostly offline evals that tolerate 24h turnaround"),
    ("SB-10", "Route simple VA documents to Haiku; tag the nonprod Bedrock account", "va-claims-ai", "ai-platform", "Architecture", 600, 2, 0.6, "2027-03",
     "VA prod Sonnet $1.4K/mo plus $2.1K untagged Sonnet in nonprod-shared; complements OPT-13 caching"),
    ("SB-11", "Autoscaling spot CI runners instead of 24x7 c6i.2xlarge; trim Actions overage", "shared-platform", "platform-eng", "Rightsizing", 650, 2, 0.7, "2027-02",
     "ci-runner on-demand $867/mo plus $488 GitHub Actions overage"),
    ("SB-12", "Atlassian seat true-up at the Feb renewal (inactive 60+ days)", "corporate", "corporate", "License hygiene", 960, 1, 0.8, "2027-02",
     "706 Jira/Confluence seats vs 700 staff; ~40 inactive accounts (synthetic access log)"),
    ("SB-13", "Delete orphaned MA PFML dev diagnostics page blob", "ma-pfml", "states-delivery", "Idle resources", 220, 1, 0.9, "2027-01",
     "stmadiag8812: 4.2 TB Standard Page Blob, no writes in 90 days (synthetic)"),
    ("SB-14", "Retire Blue Button legacy m6i.4xlarge fleet after FHIR server is fully on Fargate", "cms-bfd", "cms-delivery", "Architecture", 2400, 3, 0.5, "2027-04",
     "Legacy fleet $3.0K/mo under a Savings Plan; net of extra Fargate. Do not renew that plan at its term end"),
]
BENEF = {}
for k, p in projects.items():
    pt = p["pricing_type"]
    BENEF[k] = ("Client (T&M billed ODC)" if pt == "T&M" else
                "Nava margin (fixed price)" if pt == "FFP" else
                "Indirect rate pool" if p["billability"] == "Indirect" else
                "To confirm (state contracts)")
BENEF["Unallocated"] = "Indirect rate pool"
EFFORT = {1: "Low", 2: "Medium", 3: "High"}
STATUS_CONF = {"Approved": 0.9, "In progress": 0.85, "Proposed": 0.6}
TRACK_EFFORT = {"OPT-08": 1, "OPT-09": 1, "OPT-10": 1, "OPT-11": 2, "OPT-12": 1, "OPT-13": 2, "OPT-14": 2}
TRACK_START = {"OPT-08": "2026-12", "OPT-09": "2026-12", "OPT-10": "2027-01", "OPT-11": "2027-03",
               "OPT-12": "2027-01", "OPT-13": "2027-02", "OPT-14": "2027-02"}

backlog = []
for t in tracker:
    st = t["status"]
    if st in ("Realized", "Rejected"):
        continue
    eff = TRACK_EFFORT.get(t["opportunity_id"], 2)
    backlog.append(dict(id=t["opportunity_id"], source="Optimization tracker", title=t["title"], project=t["project"],
                        owner_team=t["owner_team"], lever=t["lever"], status=st, est_monthly_usd=float(t["est_monthly_usd"]),
                        effort=eff, confidence=STATUS_CONF[st], target_start=TRACK_START.get(t["opportunity_id"], "2027-02"),
                        evidence=(t["notes"] or f"Tracked in the optimization tracker ({t['service']})"), in_forecast="Anomaly fix: already in base forecast"
                        if t["opportunity_id"] in ("OPT-08", "OPT-09") else "Managed scenario"))
for (i, title, proj, team, lever, est, eff, conf, start, ev) in new_ops:
    backlog.append(dict(id=i, source="New (this analysis)", title=title, project=proj, owner_team=team, lever=lever,
                        status="Identified", est_monthly_usd=float(est), effort=eff, confidence=conf, target_start=start,
                        evidence=ev, in_forecast="Managed scenario"))
for b in backlog:
    if b["id"] in ("OPT-12", "SB-08"):
        b["project"] = "Several"
    elif b["id"] in ("SB-02", "SB-03", "SB-04", "SB-06", "SB-07", "SB-01"):
        b["project"] = {"SB-01": "il-ui-portal, ma-pfml", "SB-02": "cms-ab2d, cms-bfd, cms-dmod, hhs-grants", "SB-03": "cms-bfd, cms-ab2d",
                        "SB-04": "cms-bfd, cms-dmod, hhs-grants", "SB-06": "cms-dmod, va-claims-ai, hhs-grants",
                        "SB-07": "cms-bfd, cms-ab2d, cms-dmod, va-claims-ai, hhs-grants"}[b["id"]]
    b["annual_usd"] = r0(b["est_monthly_usd"] * 12)
    b["risk_adj_annual_usd"] = r0(b["annual_usd"] * b["confidence"])
    b["effort_label"] = EFFORT[b["effort"]]
    b["priority_score"] = r0(b["risk_adj_annual_usd"] / b["effort"] / 1000)
    ps = [x.strip() for x in b["project"].split(",")]
    bs = sorted({BENEF.get(x, "") for x in ps if x in BENEF})
    b["beneficiary"] = bs[0] if len(bs) == 1 else "Mixed (client, margin, indirect)"
    b["fy27_savings_usd"] = r0(sum(b["est_monthly_usd"] * b["confidence"] * (0.5 if m == b["target_start"] else 1)
                                   for m in FY27 if m >= b["target_start"]))
backlog.sort(key=lambda b: -b["priority_score"])
for n, b in enumerate(backlog, 1):
    b["rank"] = n
    b["wave"] = ("Quick win (next 30 days)" if b["effort"] == 1 and b["priority_score"] >= 8 else
                 "Next quarter" if b["priority_score"] >= 4 else "Backlog")


nov_tot = {p: sum(act.get((p, c, AS_OF), 0) for c in CATS) for p in projects}
spread_all = {p: v / sum(nov_tot.values()) for p, v in nov_tot.items()}
SPLIT = {"OPT-12": spread_all, "SB-08": spread_all,
         "SB-01": {"il-ui-portal": 0.67, "ma-pfml": 0.33},
         "SB-02": {"cms-ab2d": 0.33, "cms-bfd": 0.37, "cms-dmod": 0.18, "hhs-grants": 0.12},
         "SB-03": {"cms-bfd": 0.5, "cms-ab2d": 0.5},
         "SB-04": {"cms-bfd": 0.5, "cms-dmod": 0.3, "hhs-grants": 0.2},
         "SB-06": {"cms-dmod": 0.6, "va-claims-ai": 0.26, "hhs-grants": 0.14},
         "SB-07": {"cms-bfd": 0.45, "cms-ab2d": 0.18, "cms-dmod": 0.11, "va-claims-ai": 0.17, "hhs-grants": 0.09}}


def savings_cut(m):
    tot = defaultdict(float)
    for b in backlog:
        if b["in_forecast"] != "Managed scenario" or m < b["target_start"]:
            continue
        v = b["est_monthly_usd"] * b["confidence"] * (0.5 if m == b["target_start"] else 1)
        for p, w in SPLIT.get(b["id"], {b["project"]: 1.0}).items():
            tot[p] += v * w
    return tot


# ---------- 5. FY27 budget plan (synthetic) ----------
budget = {}
plan_notes = []
for p in projects:
    for m in FY27:
        if (p, m) in budget_hist:
            budget[(p, m)] = budget_hist[(p, m)]
        else:
            budget[(p, m)] = budget_hist[(p, "2026-11")]
for m in FY27[3:]:
    budget[("cms-bfd", m)] = 23000.0
for m in ("2027-01", "2027-02"):
    budget[("il-ui-portal", m)] += 2000
for m in FY27:
    if m >= "2027-03":
        budget[("hhs-grants", m)] += 2000
    if "2027-02" <= m <= "2027-04":
        budget[("cms-dmod", m)] += 2500
    if m >= "2027-04":
        budget[("va-claims-ai", m)] += 1500
    if m >= "2027-03":
        for p in plat_share:
            budget[(p, m)] += dd_month * 0.05 * plat_share[p] / plat_tot
    if m >= "2027-02":
        for p in projects:
            if ma_tool_share.get(p):
                budget[(p, m)] += 16923 * 0.07 * ma_tool_share[p] / tool_tot
for p in projects:
    for m in FY27:
        budget[(p, m)] = round(budget[(p, m)], -1)
budget_rows = [dict(month=m, project=p, budget_usd=budget[(p, m)],
                    source="reference/budgets.csv" if (p, m) in budget_hist else "Synthetic FY27 plan")
               for p in projects for m in FY27]
wr(INP / "fy27_budget_plan.csv", budget_rows)

# ---------- 6. forecast by project, category, month, scenario ----------
SCEN = {"low": dict(rm=0.7, tg=0.5, fix="fix_base"), "base": dict(rm=1.0, tg=1.0, fix="fix_base"),
        "high": dict(rm=1.4, tg=1.5, fix="fix_high")}
fc = defaultdict(float)  # (scen, proj, cat, month)
for s, cfg in SCEN.items():
    for m in FC_MONTHS:
        h = mi(m) + 1
        for (p, c), v in level.items():
            g = TG.get(p, 0) * cfg["tg"] if c == "Token" else 0.0
            fc[(s, p, c, m)] += v * (1 + g) ** h
        for r in roadmap:
            mult = 1.0 if r["series"][m] < 0 else cfg["rm"]
            fc[(s, r["project"], r["category"], m)] += r["series"][m] * mult
        for p, v in anom_cost(m, cfg["fix"]).items():
            fc[(s, p, "Cloud", m)] += v
for m in FC_MONTHS:  # managed = base minus risk-adjusted savings
    for p in PROJ:
        for c in CATS:
            fc[("managed", p, c, m)] = fc[("base", p, c, m)]
    for p, v in savings_cut(m).items():
        fc[("managed", p, "Cloud", m)] -= v

fc_rows = []
for s in ("low", "base", "high", "managed"):
    for p in PROJ:
        for c in CATS:
            for m in FC_MONTHS:
                v = fc.get((s, p, c, m), 0.0)
                if abs(v) > 0.005:
                    fc_rows.append(dict(scenario=s, project=p, category=c, month=m, usd=r0(v)))
for p in PROJ:
    for c in CATS:
        for m in ACT_MONTHS:
            v = act.get((p, c, m), 0.0)
            if v:
                fc_rows.append(dict(scenario="actual", project=p, category=c, month=m, usd=r0(v)))
wr(OUT / "forecast_monthly.csv", fc_rows)


def ptot(s, p, m):
    if s == "actual":
        return sum(act.get((p, c, m), 0) for c in CATS)
    return sum(fc.get((s, p, c, m), 0) for c in CATS)


def series(p, m):  # actual where available, else scenario
    return {s: (ptot("actual", p, m) if m <= AS_OF else ptot(s, p, m)) for s in ("low", "base", "high", "managed")}


# ---------- 7. contract-level budget to actual (FY27) ----------
POP = {}
for k, p in projects.items():
    aw = awards.get(p["award_id"])
    POP[k] = dict(end=aw["current_end_date"] if aw else "", potential_end=aw["potential_end_date"] if aw else "",
                  obligated=float(aw["obligated_usd"]) if aw else 0.0)
POP["va-claims-ai"] = dict(end="2027-09-30 (synthetic)", potential_end="", obligated=0.0)
WHO = {"T&M": "Client, up to the ODC ceiling", "FFP": "Nava margin", "Not public": "To confirm"}
bva = []
for p in PROJ:
    pr = projects.get(p, {})
    fyb = sum(budget.get((p, m), 0) for m in FY27)
    ytd_b = sum(budget.get((p, m), 0) for m in FY27[:2])
    ytd_a = sum(ptot("actual", p, m) for m in FY27[:2])
    eac = {s: ytd_a + sum(ptot(s, p, m) for m in FY27[2:]) for s in ("low", "base", "high", "managed")}
    vac = fyb - eac["base"]
    pct = (eac["base"] / fyb - 1) if fyb else None
    nov_var = (ptot("actual", p, AS_OF) / budget[(p, AS_OF)] - 1) if (p, AS_OF) in budget else None
    status = ("No budget" if not fyb else "Red" if pct > 0.05 or (nov_var or 0) > 0.15 else
              "Amber" if pct > 0.0 or (nov_var or 0) > 0.05 else "Green")
    bva.append(dict(project=p, program=NAMES[p], short=SHORT[p], award_id=pr.get("award_id", ""),
                    pricing=pr.get("pricing_type") or ("Indirect" if pr.get("billability") == "Indirect" else ""),
                    billability=pr.get("billability", "Unallocated"),
                    overrun_borne_by=WHO.get(pr.get("pricing_type", ""), "Indirect rate pool" if p != "Unallocated" else "Indirect rate pool until assigned"),
                    pop_current_end=POP.get(p, {}).get("end", ""), pop_potential_end=POP.get(p, {}).get("potential_end", ""),
                    fy27_budget=r0(fyb), ytd_budget=r0(ytd_b), ytd_actual=r0(ytd_a), ytd_variance=r0(ytd_a - ytd_b),
                    nov_vs_budget_pct=round(nov_var, 4) if nov_var is not None else "",
                    eac_low=r0(eac["low"]), eac_base=r0(eac["base"]), eac_high=r0(eac["high"]), eac_managed=r0(eac["managed"]),
                    variance_at_completion=r0(vac), eac_vs_budget_pct=round(pct, 4) if pct is not None else "", status=status))
wr(OUT / "contract_budget_to_actual.csv", bva)

# ---------- 8. T&M ODC ceiling runway (synthetic ceilings) ----------
direct_level = {}
for p in ("cms-bfd", "cms-ab2d"):
    direct_level[p] = direct[(p, AS_OF)]


def direct_fc(p, m):
    v = direct_level[p]
    for r in roadmap:
        if r["project"] == p and r["category"] in ("Cloud", "Token") and not r["id"].startswith("RM-04P"):
            v += r["series"][m]
    return v


ceil_cfg = [
    dict(project="cms-ab2d", period="Option period 3", start="2026-01-01", end="2026-12-31", ceiling=176000,
         note="Jan-May estimated at the June run rate (dataset starts June)"),
    dict(project="cms-ab2d", period="Option period 4 (not yet exercised)", start="2027-01-01", end="2027-12-31", ceiling=150000,
         note="Ceiling in the draft option mod; sized before the Part D data growth driver"),
    dict(project="cms-bfd", period="Option period 2", start="2026-08-17", end="2027-08-16", ceiling=150000,
         note="August prorated from Aug 17"),
]
wr(INP / "odc_ceilings.csv", ceil_cfg)
odc_rows, odc_series = [], []
for c in ceil_cfg:
    p = c["project"]
    months = []
    y, mo = int(c["start"][:4]), int(c["start"][5:7])
    while f"{y}-{mo:02d}" <= c["end"][:7]:
        months.append(f"{y}-{mo:02d}"); mo += 1
        if mo == 13:
            y, mo = y + 1, 1
    cum, hit, burned_to_date, runs = 0.0, "", 0.0, []
    for m in months:
        if m <= AS_OF:
            v = direct[(p, m)] if m >= "2026-06" else direct[(p, "2026-06")]
            if m == "2026-08" and c["start"] == "2026-08-17":
                v *= 15 / 31
            burned_to_date += v
            kind = "actual" if m >= "2026-06" else "estimate"
        else:
            v = direct_fc(p, m); kind = "forecast"
        cum += v
        runs.append(dict(month=m, usd=r0(v), cumulative=r0(cum), kind=kind))
        if not hit and cum > c["ceiling"]:
            hit = m
    odc_rows.append(dict(project=p, program=SHORT[p], period=c["period"], start=c["start"], end=c["end"],
                         ceiling_usd=c["ceiling"], burned_to_date_usd=r0(burned_to_date),
                         pct_burned=round(burned_to_date / c["ceiling"], 4), forecast_at_period_end_usd=r0(cum),
                         forecast_pct_of_ceiling=round(cum / c["ceiling"], 4), month_ceiling_exceeded=hit or "Not exceeded",
                         note=c["note"]))
    odc_series.append(dict(project=p, period=c["period"], ceiling=c["ceiling"], runs=runs))
wr(OUT / "odc_ceiling_runway.csv", odc_rows)

# ---------- 9. roadmap projection (FY27 impact by driver) ----------
rm_group = defaultdict(lambda: dict(fy27=0.0, cy2027=0.0, rows=[]))
for r in roadmap:
    key = r["id"].split("-")[0] + "-" + r["id"].split("-")[1][:2]
    g = rm_group[key]
    g.update(id=key, title=r["title"].split(" (")[0], driver=r["driver"], assumption=r["assumption"], in_budget=r["in_budget"],
             confidence=r["confidence"], owner=r["owner"])
    g["project"] = r["project"] if not g.get("project") or g["project"] == r["project"] else "Several"
    g["fy27"] += sum(r["series"][m] for m in FY27[2:])
    g["cy2027"] += sum(r["series"][m] for m in FC_MONTHS if m.startswith("2027"))
    g.setdefault("series", defaultdict(float))
    for m in FC_MONTHS:
        g["series"][m] += r["series"][m]
rm_rows = []
for k in sorted(rm_group):
    g = rm_group[k]
    rm_rows.append(dict(id=k, title=g["title"], project=g["project"], driver=g["driver"], assumption=g["assumption"],
                        in_fy27_budget=g["in_budget"], confidence=g["confidence"], owner=g["owner"],
                        fy27_impact_usd=r0(g["fy27"]), cy2027_impact_usd=r0(g["cy2027"]),
                        **{m: r0(g["series"][m]) for m in FC_MONTHS}))
wr(OUT / "roadmap_projection.csv", rm_rows)
wr(INP / "roadmap_drivers.csv", [{k: v for k, v in r.items() if k != "series"} for r in roadmap])

# ---------- 10. budget risk register ----------
B = {b["project"]: b for b in bva}
odc = {(o["project"], o["period"]): o for o in odc_rows}
ab_next = odc[("cms-ab2d", "Option period 4 (not yet exercised)")]
bfd_odc = odc[("cms-bfd", "Option period 2")]
labs_eac, labs_b = B["nava-labs"]["eac_base"], B["nava-labs"]["fy27_budget"]
va = B["va-claims-ai"]
dmod_dual = rm_group["RM-07"]["fy27"]
unalloc_fy = B["Unallocated"]["eac_base"]
state_direct = sum(direct[(p, AS_OF)] for p in ("il-ui-portal", "ma-pfml")) * 12
anom_highcase = sum(sum(anom_cost(m, "fix_high").values()) - sum(anom_cost(m, "fix_base").values()) for m in FY27[2:])
dd_gap = sum(dd_month * 0.05 for m in FY27 if m >= "2027-03")
cop = sum(seats_add * 19 for m in FY27 if m >= "2027-01")
risks = [
    dict(id="BR-01", title="VA Claims AI forecast exceeds its FY27 budget", project="va-claims-ai", category="Forecast overrun",
         cause="National rollout nearly doubles claims volume; extra EKS nodes; the idle GPU box ran all of November",
         likelihood=0.8, impact_usd=max(0, va["eac_base"] - va["fy27_budget"]),
         indicator="Monthly spend vs budget; cost per claim", threshold="Over budget by >10% for 2 months",
         reading=f"Nov {va['nov_vs_budget_pct']:+.0%} vs budget", action="Stop the GPU box (OPT-08); prompt caching and Haiku routing (OPT-13, SB-10); re-baseline the budget with the rollout volume plan; confirm JV billability",
         owner="ai-platform lead + FinOps", due="2027-01-15"),
    dict(id="BR-02", title="AB2D option year not exercised by Dec 31, or exercised with a short ODC ceiling", project="cms-ab2d", category="Contract",
         cause="Current period ends 2026-12-31; draft option ceiling was sized before data-growth driver",
         likelihood=0.5, impact_usd=max(0, ab_next["forecast_at_period_end_usd"] - ab_next["ceiling_usd"]),
         indicator="Option mod status; forecast vs proposed ceiling", threshold="No signed mod by Dec 20, or forecast >95% of ceiling",
         reading=f"Forecast {ab_next['forecast_pct_of_ceiling']:.0%} of the proposed ceiling",
         action="Give the CO the driver-based ODC estimate now; hold AB2D out of new commitments until the mod is signed", owner="CMS program lead + Contracts", due="2026-12-18"),
    dict(id="BR-03", title="Blue Button ODC ceiling runs out before the period ends", project="cms-bfd", category="Contract",
         cause="Open Enrollment and the bulk FHIR export launch lift direct cloud spend",
         likelihood=0.6, impact_usd=max(0, bfd_odc["forecast_at_period_end_usd"] - bfd_odc["ceiling_usd"]),
         indicator="Cumulative ODC vs ceiling", threshold="Forecast >100% of ceiling, or 80% burned with >3 months left",
         reading=f"{bfd_odc['pct_burned']:.0%} burned; forecast {bfd_odc['forecast_pct_of_ceiling']:.0%}; exceeded in {bfd_odc['month_ceiling_exceeded']}",
         action="Rightsize RDS (SB-03) and Savings Plan (SB-04) first; if still short, request ODC realignment by Apr 2027", owner="CMS program lead + Finance", due="2027-02-28"),
    dict(id="BR-04", title="DMOD migration dual-running costs more than budgeted (fixed price)", project="cms-dmod", category="Margin",
         cause="Legacy and new pipelines run in parallel Feb-Apr; budget covers $7.5K of it",
         likelihood=0.6, impact_usd=max(0, dmod_dual - 7500),
         indicator="Weekly DMOD cloud spend during cut-over", threshold=">$11K in any month Feb-Apr",
         reading="Not started (Feb 2027)", action="Time-box dual run to 8 weeks; decommission legacy within 30 days of cut-over; tune Glue (OPT-14)", owner="DMOD tech lead", due="2027-01-31"),
    dict(id="BR-05", title="Nava Labs token spend outgrows the grant-funded cap", project="nava-labs", category="Forecast overrun",
         cause="Agent evaluation program grows token use ~5% a month",
         likelihood=0.7, impact_usd=max(0, labs_eac - labs_b),
         indicator="Labs token spend vs $6.0K/mo cap", threshold="Over cap 2 months running",
         reading=f"Nov {B['nava-labs']['nov_vs_budget_pct']:+.0%} vs budget", action="Batch API for evals (SB-09); per-workspace monthly spend limits in Anthropic and Google consoles; ask grant PI to re-phase", owner="Nava Labs director", due="2027-01-15"),
    dict(id="BR-06", title="Open anomalies are not fixed in December", project="Several", category="Governance",
         cause=f"GPU box in VA dev and IL dev debug logging cost about ${sum(a['per_day'] for a in anom_items) * 30.4 / 1000:.1f}K a month together",
         likelihood=0.25, impact_usd=anom_highcase,
         indicator="Anomaly status in the tracker", threshold="Still open on Dec 20",
         reading="OPT-08 Approved, OPT-09 In progress", action="Owner sign-off, then stop and tag; daily cap on dev Log Analytics; SCP requiring tags on GPU instance launch", owner="FinOps", due="2026-12-20"),
    dict(id="BR-07", title="Datadog renewal lands at +10% vs +5% budgeted", project="shared-platform", category="Vendor",
         cause="Host and log volume grew; list-price uplift at renewal",
         likelihood=0.6, impact_usd=dd_gap,
         indicator="Renewal quote", threshold="Quote >5% over current run rate",
         reading="Renewal in Mar 2027", action="Exclusion filters first (OPT-12), then negotiate a committed-use tier on the lower volume", owner="platform-eng + Procurement", due="2027-02-01"),
    dict(id="BR-08", title="Copilot rollout to all engineers is unbudgeted", project="Several", category="Forecast overrun",
         cause="Decision to give every engineer Copilot (176 more seats) came after the FY27 plan",
         likelihood=0.9, impact_usd=cop,
         indicator="Seat count vs plan", threshold="Seats >400",
         reading="384 seats today", action="Fund from reclaimed seats (OPT-05, SB-12) and Claude Code model policy (SB-08); charge seats to programs as ODC where T&M allows", owner="CTO office + Finance", due="2027-01-05"),
    dict(id="BR-09", title="Unallocated spend cannot be billed or defended in audit", project="Unallocated", category="Allowability",
         cause="Untagged Bedrock calls and orphaned storage in shared accounts",
         likelihood=0.5, impact_usd=unalloc_fy * 0.5,
         indicator="Unallocated share of spend", threshold=">2% of monthly spend",
         reading="2.6% in Nov", action="Tag policy enforced by SCP; separate Bedrock application inference profiles per program; delete orphans (OPT-10)", owner="FinOps", due="2027-01-31"),
    dict(id="BR-10", title="State contracts may not reimburse cloud spend", project="Several", category="Allowability",
         cause="IL and MA pricing terms are not public; billability is still to confirm",
         likelihood=0.3, impact_usd=state_direct * 0.15,
         indicator="Billing terms confirmed with program finance", threshold="Unconfirmed after Jan close",
         reading="To confirm", action="Read both state contracts' ODC and hosting clauses; record treatment in the project reference table", owner="Finance + States program leads", due="2027-01-31"),
    dict(id="BR-11", title="Savings Plan commitments outlive a contract period", project="Several", category="Commitment",
         cause="1-year plans bought for programs whose period of performance may end or be re-competed",
         likelihood=0.2, impact_usd=1700 * 6,
         indicator="Commitment end vs PoP end per program", threshold="Any commitment ending after its program's current PoP end",
         reading="SB-04 excludes AB2D for this reason", action="Approval rule: commitments only on programs with >12 months of PoP or shared, portable workloads", owner="FinOps + Contracts", due="2027-01-01"),
]
for r in risks:
    r["impact_usd"] = r0(r["impact_usd"])
    r["exposure_usd"] = r0(r["likelihood"] * r["impact_usd"])
    r["rag"] = "Red" if r["exposure_usd"] >= 15000 else "Amber" if r["exposure_usd"] >= 5000 else "Green"
    r["likelihood_band"] = 1 + min(4, int(r["likelihood"] * 5 - 1e-9))
    r["impact_band"] = 1 if r["impact_usd"] < 5000 else 2 if r["impact_usd"] < 15000 else 3 if r["impact_usd"] < 30000 else 4 if r["impact_usd"] < 60000 else 5
risks.sort(key=lambda r: -r["exposure_usd"])
wr(OUT / "risk_register.csv", risks)
wr(OUT / "savings_backlog.csv", backlog)

# ---------- 11. early-warning flags (rules run on the latest month) ----------
flags = []
for b in bva:
    if b["project"] == "Unallocated":
        continue
    if b["nov_vs_budget_pct"] != "" and b["nov_vs_budget_pct"] > 0.05:
        flags.append(dict(rule="Month over budget >5%", project=b["short"], value=f"{b['nov_vs_budget_pct']:+.1%}", severity="Red" if b["nov_vs_budget_pct"] > 0.15 else "Amber"))
    if b["eac_vs_budget_pct"] != "" and b["eac_vs_budget_pct"] > 0.0:
        flags.append(dict(rule="FY27 forecast over budget", project=b["short"], value=f"{b['eac_vs_budget_pct']:+.1%}", severity="Red" if b["eac_vs_budget_pct"] > 0.05 else "Amber"))
for o in odc_rows:
    if o["forecast_pct_of_ceiling"] > 0.95:
        flags.append(dict(rule="ODC forecast >95% of ceiling", project=f"{o['program']}: {o['period']}", value=f"{o['forecast_pct_of_ceiling']:.0%}", severity="Red" if o["forecast_pct_of_ceiling"] > 1 else "Amber"))
for p, k in POP.items():
    e = k["end"][:10]
    if e and e[:4].isdigit() and e <= "2027-03-31" and p in projects:
        flags.append(dict(rule="Period of performance ends within 4 months", project=SHORT[p], value=e, severity="Amber"))
unalloc_share = ptot("actual", "Unallocated", AS_OF) / sum(ptot("actual", p, AS_OF) for p in PROJ)
if unalloc_share > 0.02:
    flags.append(dict(rule="Unallocated share >2%", project="All", value=f"{unalloc_share:.1%}", severity="Amber"))
wr(OUT / "early_warning_flags.csv", flags)

# ---------- 12. accuracy (reuse curated/forecast_backtest.csv) ----------
acc = defaultdict(lambda: [0.0, 0.0, 0.0])
for r in backtest:
    a = acc[r["month"]]
    a[0] += float(r["forecast_usd"]); a[1] += float(r["actual_usd"]); a[2] += abs(float(r["variance_usd"]))
acc_rows = [dict(month=m, forecast=r0(v[0]), actual=r0(v[1]), portfolio_accuracy=round(1 - abs(v[0] - v[1]) / v[1], 4),
                 project_weighted_accuracy=round(1 - v[2] / v[1], 4)) for m, v in sorted(acc.items())]

# ---------- 13. realized savings (reuse tracker) ----------
real_by_month = defaultdict(float)
for r in realized:
    real_by_month[r["month"]] += float(r["realized_usd"])
done = [t for t in tracker if t["status"] == "Realized"]

# ---------- 14. JSON for the page ----------
tot = lambda s, m: sum(series(p, m)[s] for p in PROJ)
months_all = ACT_MONTHS + FC_MONTHS
portfolio = []
for m in months_all:
    row = dict(month=m, actual=r0(sum(ptot("actual", p, m) for p in PROJ)) if m <= AS_OF else None,
               budget=r0(sum(budget.get((p, m), budget_hist.get((p, m), 0)) for p in projects)) if (m in FY27 or m in ACT_MONTHS) else None)
    for s in ("low", "base", "high", "managed"):
        row[s] = r0(sum(ptot(s, p, m) for p in PROJ)) if m > AS_OF else None
    portfolio.append(row)
by_proj = {}
for p in PROJ:
    by_proj[p] = [dict(month=m, actual=r0(ptot("actual", p, m)) if m <= AS_OF else None,
                       budget=(budget.get((p, m)) if m in FY27 else budget_hist.get((p, m))) if p in projects else None,
                       **{s: (r0(ptot(s, p, m)) if m > AS_OF else None) for s in ("low", "base", "high", "managed")})
                  for m in months_all]

fy_tot = lambda k: r0(sum(b[k] for b in bva))
summary = dict(as_of=AS_OF, fy27_budget=fy_tot("fy27_budget"), ytd_budget=fy_tot("ytd_budget"), ytd_actual=fy_tot("ytd_actual"),
               eac_low=fy_tot("eac_low"), eac_base=fy_tot("eac_base"), eac_high=fy_tot("eac_high"), eac_managed=fy_tot("eac_managed"),
               savings_pipeline_monthly=r0(sum(b["est_monthly_usd"] for b in backlog)),
               savings_pipeline_risk_adj_annual=r0(sum(b["risk_adj_annual_usd"] for b in backlog)),
               savings_fy27_in_managed=r0(sum(b["fy27_savings_usd"] for b in backlog if b["in_forecast"] == "Managed scenario")),
               realized_to_date=r0(sum(real_by_month.values())), realized_last_month=r0(real_by_month[AS_OF]),
               realized_run_rate_annual=r0(real_by_month[AS_OF] * 12), realized_count=len(done),
               accuracy_last=acc_rows[-1] if acc_rows else None,
               risk_exposure=r0(sum(r["exposure_usd"] for r in risks)), risks_red=sum(r["rag"] == "Red" for r in risks),
               roadmap_fy27=r0(sum(r["fy27_impact_usd"] for r in rm_rows)), unalloc_share=round(unalloc_share, 4),
               va_unit=round(va_unit, 4), token_growth={p: round(v, 4) for p, v in TG.items() if v})
# waterfall: FY27 budget -> run-rate -> roadmap items -> anomalies -> base -> savings -> managed
runrate_fy = sum(sum(ptot("actual", p, m) for p in PROJ) for m in FY27[:2]) + sum(
    sum(v * ((1 + (TG.get(p, 0) if c == "Token" else 0)) ** (mi(m) + 1)) for (p, c), v in level.items()) for m in FY27[2:])
flat_fy = sum(sum(ptot("actual", p, m) for p in PROJ) for m in FY27[:2]) + sum(sum(level.values()) for m in FY27[2:])
anom_fy = sum(sum(anom_cost(m, "fix_base").values()) for m in FY27[2:])
wf = [dict(label="FY27 budget", value=summary["fy27_budget"], kind="total"),
      dict(label="Run rate vs budget", value=r0(flat_fy - summary["fy27_budget"]), kind="delta"),
      dict(label="Organic AI token growth", value=r0(runrate_fy - flat_fy), kind="delta")]
for r in sorted(rm_rows, key=lambda r: -abs(r["fy27_impact_usd"])):
    wf.append(dict(label=r["title"], value=r["fy27_impact_usd"], kind="delta", id=r["id"]))
wf.append(dict(label="Open anomalies until fixed", value=r0(anom_fy), kind="delta"))
wf.append(dict(label="Base forecast", value=summary["eac_base"], kind="total"))
wf.append(dict(label="Savings backlog (risk-adjusted)", value=r0(summary["eac_managed"] - summary["eac_base"]), kind="delta"))
wf.append(dict(label="Managed forecast", value=summary["eac_managed"], kind="total"))

data = dict(summary=summary, portfolio=portfolio, by_project=by_proj, names=SHORT, bva=bva, odc=odc_rows, odc_series=odc_series,
            roadmap=rm_rows, waterfall=wf, risks=risks, backlog=backlog, flags=flags, accuracy=acc_rows,
            realized=[dict(month=m, usd=r0(v)) for m, v in sorted(real_by_month.items())],
            realized_items=[dict(id=t["opportunity_id"], title=t["title"], project=t["project"], lever=t["lever"],
                                 implemented=t["implemented_on"], est=float(t["est_monthly_usd"]), last=float(t["realized_last_month_usd"]),
                                 to_date=float(t["realized_to_date_usd"]), rate=float(t["realization_rate"] or 0)) for t in done],
            fy27=FY27, fc_months=FC_MONTHS, act_months=ACT_MONTHS,
            budget_plan=budget_rows,
            roadmap_raw=[dict(g=r["id"].split("-")[0] + "-" + r["id"].split("-")[1][:2], p=r["project"],
                              s=[r["series"][m] for m in FC_MONTHS]) for r in roadmap])
(OUT / "forecast_data.json").write_text(json.dumps(data, separators=(",", ":")))
tpl = (ROOT / "forecasting" / "page_template.html")
if tpl.exists():
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    (ROOT / "forecasting" / "finops_forecast_page.html").write_text(tpl.read_text().replace("/*DATA*/null", js))
print(json.dumps(summary, indent=1))
print("roadmap", [(r["id"], r["fy27_impact_usd"]) for r in rm_rows])
for b in bva:
    print(f"{b['short']:24} B {b['fy27_budget']:>10,.0f} EAC {b['eac_base']:>10,.0f} M {b['eac_managed']:>10,.0f} {b['status']} nov {b['nov_vs_budget_pct']}")
for o in odc_rows:
    print(o)
for r in risks:
    print(r["id"], r["rag"], r["impact_usd"], r["exposure_usd"], r["reading"])
for f in flags:
    print(f)
