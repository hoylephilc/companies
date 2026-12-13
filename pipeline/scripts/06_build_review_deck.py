"""Build the monthly spend review deck (Slides artifact files) from curated data.

Writes decks/monthly_spend_review/project/{deck.json, deck.css, slides/*.html}.
All spend figures are SYNTHETIC; programs and award IDs are real public data.
"""
import json
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CUR, REF = ROOT / "curated", ROOT / "reference"
OUT = ROOT / "decks" / "monthly_spend_review" / "project"
M, PM = "2026-11", "2026-10"
MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
MLAB = {"2026-06": "Jun", "2026-07": "Jul", "2026-08": "Aug", "2026-09": "Sep", "2026-10": "Oct", "2026-11": "Nov"}

NAMES = {
    "va-claims-ai": "VA claims & AI (JV)", "cms-bfd": "CMS Blue Button 2.0", "cms-ab2d": "CMS AB2D",
    "cms-dmod": "CMS DMOD", "hhs-grants": "Simpler Grants.gov", "il-ui-portal": "Illinois UI",
    "ma-pfml": "Massachusetts PFML", "nava-labs": "Nava Labs", "shared-platform": "Shared platform",
    "corporate": "Corporate", "Unallocated": "Unallocated",
}

summ = pd.read_csv(CUR / "monthly_summary_by_project.csv")
bud = pd.read_csv(REF / "budgets.csv")
sc = pd.read_csv(CUR / "finops_scorecard_monthly.csv")
trk = pd.read_csv(CUR / "optimization_tracker.csv")
sav = pd.read_csv(CUR / "savings_realized_monthly.csv")
fb = pd.read_csv(CUR / "forecast_backtest.csv")
an = pd.read_csv(CUR / "anomalies.csv")
bm = pd.read_csv(REF / "business_metrics.csv")
foc = pd.read_csv(CUR / "focus_unified_allocated.csv", low_memory=False,
                  usecols=["x_Month", "x_Project", "x_SpendDomain", "x_Billability", "ProviderName",
                           "ServiceName", "x_Model", "EffectiveCost"])

proj = summ.groupby("x_Project")[MONTHS].sum()
dom = summ.groupby("x_SpendDomain")[MONTHS].sum()
tot = proj.sum()
total, prev = tot[M], tot[PM]
b = bud[bud.month == M].set_index("project").budget_usd
budget_total = b.sum()


def scv(metric, month=M):
    r = sc[(sc.month == month) & (sc.metric == metric)]
    return float(r.value.iloc[0]) if len(r) else float("nan")


def k(x, d=1):
    return f"${x / 1000:,.{d}f}K"


def usd(x):
    return f"${x:,.0f}"


def pct(x, d=1, sign=False):
    return f"{x * 100:+.{d}f}%" if sign else f"{x * 100:.{d}f}%"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


slides = {}
SHORT = {"OPT-01": "Blue Button log level", "OPT-02": "AB2D Fargate rightsizing", "OPT-03": "AB2D S3 Intelligent-Tiering",
         "OPT-04": "Illinois nonprod schedule", "OPT-05": "GitHub and Copilot seats", "OPT-06": "MA PFML SQL reservation",
         "OPT-07": "Blue Button Savings Plan"}
SRC = "Synthetic billing data for a portfolio demo. Programs and award IDs are real (USAspending); spend is not."


def S(sid, body, cls="foot", notes="", source=SRC):
    src = f'<p class="source">{esc(source)}</p>' if source else ""
    slides[sid] = f'<section id="{sid}" class="{cls}">\n{body}\n{src}\n<aside>{esc(notes)}</aside>\n</section>\n'


# ---------- numbers ----------
mom = total / prev - 1
vs_bud = total / budget_total - 1
tok = dom.loc["Token"]
saved_m = scv("Realized savings (month)")
saved_td = trk.realized_to_date_usd.sum()
fa = scv("Forecast accuracy (portfolio)")
tagcov = scv("Cloud spend allocated by tag")
an_nov = an[an.end >= "2026-11-01"]
an_excess = an_nov.excess_cost.sum()
bill = foc[foc.x_Month == M].groupby("x_Billability").EffectiveCost.sum()

# ---------- 1 cover ----------
S("cover", f"""<p class="eyebrow">FinOps · monthly spend review</p>
<h1>November 2026 cloud, tool and AI spend</h1>
<p class="sub">{k(total)} total, {pct(vs_bud, 1, True)} against budget. Two fixable leaks explain the overrun; savings with engineering are tracking at {pct(scv('Realized vs estimated savings'), 0)} of estimate.</p>
<p class="small cov-meta">Prepared for Finance leadership · client appendix for CMS · data through Nov 30, 2026</p>""",
  cls="dark", notes="Open with the bottom line: slightly over budget, both causes found, both have owners and dates. Then walk the pack in order: summary, trend, budget, drivers, contracts, anomalies, AI, unit costs, savings, scorecard, outlook, asks.")

# ---------- 2 summary ----------
S("summary", f"""<p class="eyebrow">Summary</p>
<h2>Spend rose {pct(mom, 1)} to {k(total)}; the overrun is two leaks, not demand</h2>
<div class="tiles">
<div class="tile"><p class="big">{k(total)}</p><p>November effective spend, up {k(total - prev)} from October</p></div>
<div class="tile"><p class="big">{pct(vs_bud, 1, True)}</p><p>against the {k(budget_total)} monthly budget</p></div>
<div class="tile"><p class="big">{k(an_excess)}</p><p>excess from two unplanned anomalies, both in dev</p></div>
<div class="tile mint"><p class="big">{k(saved_m)}</p><p>savings realized with engineering this month</p></div>
</div>
<div class="cols" style="margin-top:56px">
<div class="col"><h3>What went well</h3><p class="body">Six of ten programs are at or under budget. AB2D is 17% under after rightsizing and storage tiering. Forecast accuracy held at {pct(fa)}.</p></div>
<div class="col"><h3>What needs action</h3><p class="body">An untagged GPU box in VA dev ({k(an_nov.excess_cost.iloc[0])}) and debug logging in Illinois dev ({k(an_nov.excess_cost.iloc[1])}). Fixes are approved or in progress.</p></div>
<div class="col"><h3>What to watch</h3><p class="body">AI token spend is {pct(tok[M] / total, 0)} of the total and up {pct(tok[M] / tok['2026-06'] - 1, 0)} since June. Tag coverage is {pct(tagcov)} against a 90% target.</p></div>
</div>""", notes="If the CFO reads one slide, it is this one. Excluding the two anomalies, November would have been about 2% under budget.")

# ---------- 3 trend ----------
order = ["Cloud", "Tool", "Token", "Platform"]
colors = {"Cloud": "#257de0", "Tool": "#f47230", "Token": "#00b894", "Platform": "#6a4ce2"}
mx = tot.max()
H = 420
cols_html = ""
for m in MONTHS:
    segs = ""
    for d_ in order:
        h = dom.loc[d_, m] / mx * H
        segs += f'<div class="seg" style="height:{h:.0f}px;background:{colors[d_]}"></div>'
    cols_html += f'<div class="scol"><p class="sval">{k(tot[m], 0)}</p><div class="stack">{segs}</div><p class="slab">{MLAB[m]}</p></div>'
legend = "".join(f'<span class="lg"><i style="background:{colors[d_]}"></i>{d_} {k(dom.loc[d_, M], 1)}</span>' for d_ in order)
S("trend", f"""<p class="eyebrow">Six-month trend</p>
<h2>Growth is coming from AI tokens and cloud, while tool spend is flat</h2>
<div style="display:flex;gap:80px;flex:1">
<div class="stackchart">{cols_html}</div>
<div style="width:560px;display:flex;flex-direction:column;gap:28px">
<div class="legend">{legend}</div>
<p class="body">AI token spend grew from {k(tok['2026-06'])} in June to {k(tok[M])} in November, mostly Anthropic API use in Nava Labs and VA.</p>
<p class="body">Cloud dipped in Aug and Sep as savings landed, then rose in November with the two anomalies.</p>
<p class="body">Tool spend (GitHub, Datadog, Atlassian, PagerDuty) is flat; reclaimed GitHub seats offset new hires.</p>
</div></div>""", notes="Stacked by spend domain. Cloud = AWS, Azure, GCP infrastructure. Tool = SaaS seats. Token = model APIs and Bedrock. Platform = shared observability and CI.")

# ---------- 4 budget ----------
rows = ""
bp = [p for p in b.index]
bp.sort(key=lambda p: -(proj.loc[p, M] / b[p] - 1))
for p in bp:
    a, bb = proj.loc[p, M], b[p]
    v = a / bb - 1
    w = min(abs(v), 0.35) / 0.35 * 300
    cls = "over" if v > 0.02 else ("under" if v < -0.02 else "near")
    bar = f'<div class="vbar {cls}" style="width:{w:.0f}px;{"margin-left:300px" if v >= 0 else f"margin-left:{300 - w:.0f}px"}"></div>'
    rows += f'<tr><td>{NAMES[p]}</td><td class="num">{usd(a)}</td><td class="num">{usd(bb)}</td><td class="num">{pct(v, 1, True)}</td><td class="vcell">{bar}</td></tr>'
rows += f'<tr class="tot"><td>Unallocated (no budget)</td><td class="num">{usd(proj.loc["Unallocated", M])}</td><td class="num">n/a</td><td class="num"></td><td></td></tr>'
rows += f'<tr class="tot"><td>Total</td><td class="num">{usd(total)}</td><td class="num">{usd(budget_total)}</td><td class="num">{pct(vs_bud, 1, True)}</td><td></td></tr>'
S("budget", f"""<p class="eyebrow">Budget vs actual · November</p>
<h2>VA is 32% over budget; AB2D's savings cover most of it</h2>
<table class="bt"><tr><th>Program</th><th class="num">Actual</th><th class="num">Budget</th><th class="num">Variance</th><th class="vcell"><span class="axis">under · over</span></th></tr>{rows}</table>""",
  notes="Budgets are monthly, set per program. CMS Blue Button budget was raised to $27.5K from October for Open Enrollment. Variance bars are capped at 35% for display.")

# ---------- 5 drivers (bridge Oct -> Nov) ----------
delta = (proj[M] - proj[PM]).sort_values()
gpu = an_nov.excess_cost.iloc[0]
ilog = an_nov.excess_cost.iloc[1]
bfd_d = delta["cms-bfd"]
va_other = delta["va-claims-ai"] - gpu * 25 / 25  # GPU excess sits inside VA delta
items = [("October total", prev, "base"),
         ("VA GPU instance left running", gpu, "up"),
         ("VA claims volume and tokens", delta["va-claims-ai"] - gpu + an[an.service == "Amazon Bedrock"].excess_cost.sum(), "up"),
         ("Illinois dev debug logging", ilog, "up"),
         ("Blue Button Open Enrollment", bfd_d, "up"),
         ("AB2D savings (Fargate, S3)", delta["cms-ab2d"], "down")]
used = sum(v for _, v, t in items[1:])
items.append(("Everything else", (total - prev) - used, "up" if (total - prev) - used > 0 else "down"))
items.append(("November total", total, "base"))
lo, hi = prev - 2500, total + 3000
scale = 1000 / (hi - lo)
run = prev
brows = ""
for lab, v, t in items:
    if t == "base":
        left, w, txt = 0, (v - lo) * scale, k(v)
    else:
        a0, a1 = sorted([run, run + v])
        left, w, txt = (a0 - lo) * scale, max(abs(v) * scale, 4), f"{'+' if v >= 0 else '−'}{k(abs(v))}"
        run += v
    brows += f'<div class="brow"><p class="blab">{lab}</p><div class="btrack"><div class="bseg {t}" style="margin-left:{left:.0f}px;width:{w:.0f}px"></div></div><p class="bval">{txt}</p></div>'
S("drivers", f"""<p class="eyebrow">What changed · October to November</p>
<h2>Two dev leaks added {k(gpu + ilog)}; Open Enrollment was planned</h2>
<div class="bridge">{brows}</div>
<p class="small" style="margin-top:24px">Bars start at {k(lo, 0)}, not zero, so the changes are visible. October included a $608 Bedrock retry loop that did not recur.</p>""",
  notes="Bridge from October to November. VA claims volume rose 12% (77K to 86K claims), so part of VA growth is real demand. The GPU instance is pure waste. Blue Button's rise is the expected Medicare Open Enrollment peak (Oct 15 to Dec 7), already in the raised budget.")

# ---------- 6 billability ----------
bl = [("Billable ODC (T&M)", "T&M orders: Blue Button, AB2D", "#257de0"),
      ("Absorbed in fixed price (FFP)", "FFP orders: DMOD, Simpler Grants", "#f47230"),
      ("Billable status to confirm", "VA via JV, Illinois, Massachusetts", "#f2a600"),
      ("Indirect", "Labs, shared platform, corporate", "#6a4ce2"),
      ("Unallocated", "No tag or rule yet", "#8a8f98")]
bt = sum(bill.get(x, 0) for x, _, _ in bl)
bar = "".join(f'<div style="width:{bill.get(x, 0) / bt * 1664:.0f}px;background:{c}"></div>' for x, _, c in bl)
cards = "".join(f'<div class="bcard"><i style="background:{c}"></i><p class="big2">{k(bill.get(x, 0))}</p><h3>{x}</h3><p>{d} · {pct(bill.get(x, 0) / bt, 0)}</p></div>' for x, d, c in bl)
S("billability", f"""<p class="eyebrow">Spend by contract type</p>
<h2>Only {pct(bill['Billable ODC (T&M)'] / bt, 0)} of spend is clearly billable; another {pct(bill['Billable status to confirm'] / bt, 0)} still needs a contract answer</h2>
<div class="hbar">{bar}</div>
<div class="bcards">{cards}</div>
<p class="body" style="margin-top:40px;max-width:1500px">Every dollar saved on a fixed-price order goes straight to margin. The {k(bill['Billable status to confirm'])} "to confirm" bucket is the largest: I need the VA JV agreement and the state contracts to know whether cloud is passed through.</p>""",
  notes="Pricing types come from USAspending for the federal orders. Billability per order is my working assumption until contracts confirms. Spend is synthetic.")

# ---------- 7 anomalies ----------
arows = ""
for _, r in an.sort_values("start", ascending=False).iterrows():
    arows += f'<tr><td>{NAMES.get(r.project, r.project)} · {r.environment}</td><td>{esc(r.service)}</td><td>{MLAB[r.start[:7]]} {int(r.start[8:])} to {int(r.end[8:])}</td><td class="num">{usd(r.excess_cost)}</td><td>{esc(r.explanation.split(";")[0])}</td></tr>'
S("anomalies", f"""<p class="eyebrow">Anomalies and actions</p>
<h2>All three unplanned spikes were in dev or batch jobs, and each has an owner</h2>
<table class="at"><tr><th>Where</th><th>Service</th><th>Dates</th><th class="num">Excess</th><th>Cause</th></tr>{arows}</table>
<div class="cols" style="margin-top:48px">
<div class="col"><h3>Action: GPU box</h3><p class="body">AI platform team stops it this week and moves fine-tune runs to scheduled jobs (OPT-08, about $4.1K a month).</p></div>
<div class="col"><h3>Action: IL logging</h3><p class="body">States team turns off debug logs and sets a daily cap on the dev workspace (OPT-09, in progress).</p></div>
<div class="col"><h3>Control gap</h3><p class="body">The GPU box had no tags, so it took 25 days to route. Tag policy at launch would have caught it on day 1.</p></div>
</div>""", notes="Detection rule: daily cost above 1.6x the trailing 14-day median and above $60 a day. Blue Button's Open Enrollment rise is flagged as expected and left out.")

# ---------- 8 AI tokens ----------
t = foc[foc.x_SpendDomain == "Token"]
tp = t.groupby(["x_Month", "ProviderName"]).EffectiveCost.sum().unstack(fill_value=0)
tproj = t[t.x_Month == M].groupby("x_Project").EffectiveCost.sum().sort_values(ascending=False)
pc = {"Anthropic": "#257de0", "AWS": "#f47230", "Google Cloud": "#00b894", "OpenAI": "#f2a600", "Microsoft": "#6a4ce2"}
pord = [p for p in pc if p in tp.columns]
tm = tp.sum(axis=1).max()
tcols = ""
for m in MONTHS:
    segs = "".join(f'<div class="seg" style="height:{tp.loc[m, p] / tm * 440:.0f}px;background:{pc[p]}"></div>' for p in pord)
    tcols += f'<div class="scol"><p class="sval">{k(tp.loc[m].sum(), 1)}</p><div class="stack">{segs}</div><p class="slab">{MLAB[m]}</p></div>'
tleg = "".join(f'<span class="lg"><i style="background:{pc[p]}"></i>{"AWS Bedrock" if p == "AWS" else ("Azure OpenAI" if p == "Microsoft" else ("Vertex AI" if p == "Google Cloud" else p))}</span>' for p in pord)
top = "".join(f'<tr><td>{NAMES[p]}</td><td class="num">{usd(v)}</td></tr>' for p, v in tproj.head(5).items())
S("tokens", f"""<p class="eyebrow">AI token spend</p>
<h2>Token spend is up {pct(tok[M] / tok['2026-06'] - 1, 0)} since June and is now {pct(tok[M] / total, 0)} of the total</h2>
<div style="display:flex;gap:80px;flex:1">
<div style="flex:1"><div class="stackchart tchart">{tcols}</div><div class="legend row" style="margin-top:24px">{tleg}</div></div>
<div style="width:520px"><h3>Largest users, November</h3><table class="at">{top}</table>
<p class="body" style="margin-top:32px">VA token use grew with claims volume, but cost per claim is down from $0.22 in June. The next lever is prompt caching on VA classification (OPT-13).</p></div>
</div>""", notes="Token spend includes direct Anthropic and OpenAI API invoices plus Bedrock, Vertex AI and Azure OpenAI usage from cloud bills. Claude Code seats are allocated by engineering seats.")

# ---------- 9 unit economics ----------
units = [("Cost per VA claim processed", "va-claims-ai", "$", 3), ("Cost per 1M Blue Button API calls", "cms-bfd", "$", 0),
         ("Cost per 1M AB2D claims records", "cms-ab2d", "$", 2), ("Cost per Illinois UI claim", "il-ui-portal", "$", 3),
         ("Cost per MA PFML application", "ma-pfml", "$", 3), ("Tool spend per engineer seat", None, "$", 0)]
ucards = ""
for met, p, _, d in units:
    now, was, jun = scv(met), scv(met, PM), scv(met, "2026-06")
    ch = now / was - 1
    cls = "good" if ch < -0.005 else ("bad" if ch > 0.005 else "")
    ucards += f'<div class="ucard"><p class="small">{met}</p><p class="big2">${now:,.{d}f}</p><p class="chg {cls}">{pct(ch, 1, True)} vs Oct · {pct(now / jun - 1, 0, True).replace('-0%', '0%').replace('+0%', '0%')} vs Jun</p></div>'
S("units", f"""<p class="eyebrow">Unit economics</p>
<h2>Cost per unit of work is falling on four of six measures</h2>
<div class="ugrid">{ucards}</div>
<p class="body" style="margin-top:40px;max-width:1600px">Unit costs separate real demand from waste. Blue Button calls doubled since June while cost per million calls fell 42%. VA's November rise is the GPU leak; without it, cost per claim would be about $0.15.</p>""",
  notes="Volumes are synthetic but scaled to public program descriptions. Units divide each program's fully allocated cost (including its share of shared tools) by its main volume driver.")

# ---------- 10 savings ----------
real = trk[trk.status == "Realized"].copy()
mxs = max(real.est_monthly_usd.max(), real.realized_last_month_usd.max())
srows = ""
for _, r in real.sort_values("est_monthly_usd", ascending=False).iterrows():
    w1 = r.realized_last_month_usd / mxs * 380
    w0 = r.est_monthly_usd / mxs * 380
    srows += f'<div class="srow"><p class="slab2">{r.opportunity_id} · {SHORT[r.opportunity_id]}</p><div class="strack"><div class="sbar" style="width:{w1:.0f}px"></div><div class="stick" style="left:{w0:.0f}px"></div></div><p class="sv">{usd(r.realized_last_month_usd)} / {usd(r.est_monthly_usd)}</p></div>'
pipe = trk[trk.status.isin(["Approved", "In progress", "Proposed"])]
S("savings", f"""<p class="eyebrow">Savings with engineering</p>
<h2>{k(saved_m)} saved in November, {pct(scv('Realized vs estimated savings'), 0)} of what we estimated</h2>
<div style="display:flex;gap:48px;flex:1">
<div style="flex:1;min-width:0"><p class="small" style="margin-bottom:20px">Realized in November vs monthly estimate (tick)</p>{srows}</div>
<div style="width:520px;flex-shrink:0;display:flex;flex-direction:column;gap:24px">
<div class="tile"><p class="big">{k(saved_td)}</p><p>realized to date across 7 changes</p></div>
<div class="tile mint"><p class="big">{k(pipe.est_monthly_usd.sum())}</p><p>a month more in the pipeline: {len(pipe)} items approved, in progress or proposed</p></div>
<p class="small">Savings are measured against a counterfactual baseline, not taken from the estimate.</p>
</div></div>""", notes="Realized is measured: for usage changes, the pre-change run rate times volume; for commitments, on-demand equivalent minus effective cost. OPT-15 (downsizing MA SQL) was rejected by the program for performance reasons and is shown in the tracker, not here.")

# ---------- 11 scorecard ----------
keep = ["Spend vs budget", "Savings as share of spend", "Realized vs estimated savings", "Forecast accuracy (portfolio)",
        "Forecast accuracy (project-weighted)", "Cloud spend allocated by tag", "Unallocated share", "Savings Plan utilization", "Unplanned anomalies"]
cur = sc[(sc.month == M) & sc.metric.isin(keep)].set_index("metric")
prv = sc[(sc.month == PM) & sc.metric.isin(keep)].set_index("metric")
srow = ""
for mtr in keep:
    r = cur.loc[mtr]
    fmt = (lambda x: f"{x:.0f}") if r.unit == "count" else (lambda x: pct(x, 1, mtr == "Spend vs budget"))
    tgt = ("0%" if r.target == 0 and r.unit != "count" else fmt(r.target)) if pd.notna(r.target) else ""
    ok = r.status == "On target"
    srow += f'<tr><td>{mtr}</td><td class="num">{fmt(prv.loc[mtr].value)}</td><td class="num"><b>{fmt(r.value)}</b></td><td class="num">{tgt}</td><td><span class="st {"ok" if ok else "off"}">{"● On target" if ok else "▲ Off target"}</span></td></tr>'
n_ok = (cur.status == "On target").sum()
S("scorecard", f"""<p class="eyebrow">FinOps scorecard</p>
<h2>{n_ok} of {len(keep)} measures on target; tagging and anomalies are the gaps</h2>
<table class="sc"><tr><th>Measure</th><th class="num">October</th><th class="num">November</th><th class="num">Target</th><th>Status</th></tr>{srow}</table>""",
  notes="Targets are my proposed day-1 targets, to agree with Finance. Tag coverage is the share of cloud spend allocated by a tag rather than by a rule or default; 90% is a common first-year goal.")

# ---------- 12 forecast + outlook ----------
pmx = foc.groupby(["x_Project", "x_Month"]).EffectiveCost.sum().unstack(fill_value=0)[MONTHS]
hist = pmx[MONTHS[-3:]]
g = hist.pct_change(axis=1).mean(axis=1).clip(-0.15, 0.15).fillna(0)
dec_model = (hist[M] * (1 + g)).sum()
adj = [("GPU instance stopped (OPT-08)", -gpu / 25 * 31), ("IL dev logging fixed (OPT-09)", -ilog / 13 * 31 * 0.8),
       ("Open Enrollment ends Dec 7", -0.12 * proj.loc["cms-bfd", M])]
dec_adj = dec_model + sum(v for _, v in adj)
port = fb.groupby("month")[["forecast_usd", "actual_usd"]].sum()
frows = "".join(f'<tr><td>{MLAB[m]}</td><td class="num">{usd(r.forecast_usd)}</td><td class="num">{usd(r.actual_usd)}</td><td class="num">{pct(1 - abs(r.actual_usd - r.forecast_usd) / r.actual_usd)}</td></tr>' for m, r in port.iterrows())
arow = "".join(f'<tr><td>{l}</td><td class="num">{"−" if v < 0 else "+"}{usd(abs(v))}</td></tr>' for l, v in adj)
S("outlook", f"""<p class="eyebrow">Forecast accuracy and December outlook</p>
<h2>The trailing model has been {pct(fa, 0)} accurate; December lands near {k(dec_adj, 0)}</h2>
<div class="cols">
<div class="col"><h3>Back-test, portfolio level</h3><table class="at"><tr><th>Month</th><th class="num">Forecast</th><th class="num">Actual</th><th class="num">Accuracy</th></tr>{frows}</table></div>
<div class="col"><h3>December outlook (synthetic projection)</h3><table class="at"><tr><td>Trailing model</td><td class="num">{usd(dec_model)}</td></tr>{arow}<tr class="tot"><td>Adjusted outlook</td><td class="num">{usd(dec_adj)}</td></tr><tr><td>December budget</td><td class="num">{usd(budget_total)}</td></tr></table>
<p class="body" style="margin-top:24px">If both fixes land this week, December comes in about {pct(1 - dec_adj / budget_total, 0)} under budget. The driver-based FY27 forecast lands at $134.7K (range $134.5K to $139.7K), because it assumes the leaks run to mid-December.</p></div>
</div>""", notes="Model: next month = last month x (1 + average month-over-month growth of the last 3 months), capped at plus or minus 15%, per program. Adjustments are known events the model cannot see. The forecasting workstream builds the fuller driver-based model.")

# ---------- 13 asks ----------
S("asks", f"""<p class="eyebrow">Decisions and asks</p>
<h2>Four things I need from Finance leadership</h2>
<div class="qlist">
<div class="q"><h3>1 · Confirm billability</h3><p>Send the VA JV and state contract terms so {k(bill['Billable status to confirm'])} a month moves out of "to confirm".</p></div>
<div class="q"><h3>2 · Tag policy at launch</h3><p>Back a rule that untagged resources cannot be created in AWS and Azure accounts. It closes the gap behind the GPU leak.</p></div>
<div class="q"><h3>3 · Agree the targets</h3><p>Approve the scorecard targets: 90% tag coverage, forecast accuracy above 95%, savings at least 5% of spend.</p></div>
<div class="q"><h3>4 · AI spend guardrails</h3><p>Set a monthly token budget per program, with alerts at 80%, before AI use grows further.</p></div>
</div>""", cls="dark", source="", notes="Each ask has a dollar figure or a control behind it. These are the decisions that change next month's numbers.")

# ---------- 14/15 client appendix ----------
def client(sid, p, metric, unit_name, unit_metric, opps, extra):
    s = proj.loc[p]
    vol = bm[(bm.project == p) & (bm.month.isin(MONTHS))].set_index("month").value
    mx_ = s[MONTHS].max()
    bars = "".join(f'<div class="scol"><p class="sval">{k(s[m], 1)}</p><div class="stack"><div class="seg" style="height:{s[m] / mx_ * 360:.0f}px;background:#257de0"></div></div><p class="slab">{MLAB[m]}</p></div>' for m in MONTHS)
    u_now, u_jun = scv(unit_metric), scv(unit_metric, "2026-06")
    orow = "".join(f'<tr><td>{esc(r.title.split(";")[0].split(" (")[0])}</td><td class="num">{usd(r.realized_to_date_usd)}</td></tr>' for _, r in trk[trk.opportunity_id.isin(opps)].iterrows())
    S(sid, f"""<p class="eyebrow">Client appendix · {NAMES[p]}</p>
<h2>{extra[0]}</h2>
<div style="display:flex;gap:80px;flex:1">
<div style="flex:1"><p class="small" style="margin-bottom:16px">Monthly hosting and tooling cost</p><div class="stackchart cchart">{bars}</div></div>
<div style="width:620px;display:flex;flex-direction:column;gap:24px">
<div class="tile"><p class="big">${u_now:,.2f}</p><p>{unit_name}, {pct(u_now / u_jun - 1, 0, True)} since June while volume went from {vol['2026-06']:,.0f} to {vol[M]:,.0f} {metric}</p></div>
<h3>Savings delivered to date</h3><table class="at">{orow}</table>
<p class="body">{extra[1]}</p>
</div></div>""", source="Client view: no margin or internal cost data. " + SRC,
      notes="Client-facing page. It shows what the program costs to run, unit cost and savings returned. It leaves out margin, billability and other programs.")


client("client-bfd", "cms-bfd", "million API calls", "cost per 1M API calls", "Cost per 1M Blue Button API calls",
       ["OPT-01", "OPT-07"], ("Blue Button 2.0 handled Open Enrollment peak traffic at a lower cost per call",
                              "December cost should fall about 12% once Open Enrollment ends on Dec 7."))
client("client-ab2d", "cms-ab2d", "million claims records", "cost per 1M claims records", "Cost per 1M AB2D claims records",
       ["OPT-02", "OPT-03"], ("AB2D now costs 17% less to run than budgeted, with volume up",
                              "Rightsizing and storage tiering together save about $3K a month, passed through as lower ODCs."))

# ---------- 16 method ----------
S("method", """<p class="eyebrow">Method and data</p>
<h2>How these numbers are built</h2>
<div class="cols">
<div class="col"><h3>Sources</h3><p class="body">AWS CUR 2.0 (GovCloud), Azure cost export, GCP billing export, SaaS invoices, Anthropic and OpenAI usage exports. All normalized to the FOCUS 1.2 standard.</p></div>
<div class="col"><h3>Allocation</h3><p class="body">Tags first, then naming rules, then account defaults. Shared tools are split by seats, headcount, on-call users or usage. Totals are checked to reconcile.</p></div>
<div class="col"><h3>What is real</h3><p class="body">Program names, award IDs, pricing types and agencies come from USAspending. Every dollar of spend, budget and volume here is synthetic, built for a portfolio demo.</p></div>
</div>
<p class="body" style="margin-top:48px">Live dashboard, workbook and the scripts that build this pack sit in the finops project folder; the pack rebuilds from data with one command.</p>""",
  source="Built by Phil as a day-1 FinOps working sample. Not Nava data.", notes="Be clear in the room: the programs are real, the spend is invented.")

ORDER = ["cover", "summary", "trend", "budget", "drivers", "billability", "anomalies", "tokens", "units", "savings",
         "scorecard", "outlook", "asks", "client-bfd", "client-ab2d", "method"]
assert set(ORDER) == set(slides)

CSS = """section{padding:128px;background:#fbfbf8;color:#14161a;font-family:'Inter',Arial,sans-serif;font-size:28px;line-height:1.4;display:flex;flex-direction:column}
section.foot{padding:128px 128px 160px}
section.dark{background:#14161a;color:#fbfbf8}
h1,h2,h3{font-family:'Space Grotesk',Arial,sans-serif;margin:0;font-weight:600;line-height:1.1}
h1{font-size:104px;max-width:1500px}
h2{font-size:56px;margin-bottom:48px;max-width:1600px}
h3{font-size:30px;margin-bottom:12px}
p{margin:0}
.eyebrow{font-size:24px;font-weight:600;letter-spacing:3px;text-transform:uppercase;color:#0a7a4a;margin-bottom:20px}
.dark .eyebrow{color:#b8f5d0}
.sub{font-size:40px;color:#c9ccd2;margin-top:40px;max-width:1450px}
.cov-meta{margin-top:auto;color:#9aa0a8}
.body{color:#3d424a;font-size:28px}
.small{font-size:24px;color:#5b616b}
.dark .small{color:#9aa0a8}
.source{position:absolute;left:128px;bottom:64px;width:1664px;font-size:24px;color:#6b717b}
.dark .source{color:#9aa0a8}
.cols{display:flex;gap:48px}
.col{flex:1;display:flex;flex-direction:column;gap:12px}
.tiles{display:flex;gap:32px}
.tile{flex:1;background:#fff;border:2px solid #e4e4de;border-radius:16px;padding:28px 32px;display:flex;flex-direction:column;gap:10px}
.tile p{font-size:24px;color:#3d424a}
.tile.mint{background:#b8f5d0;border-color:#b8f5d0}
.big{font-family:'Space Grotesk',Arial,sans-serif;font-size:64px!important;font-weight:600;color:#14161a!important;line-height:1}
.big2{font-family:'Space Grotesk',Arial,sans-serif;font-size:48px;font-weight:600;line-height:1.05}
.stackchart{display:flex;gap:36px;align-items:flex-end;flex:1}
.stack{border-bottom:2px solid #14161a}
.scol{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end}
.stack{width:100%;display:flex;flex-direction:column-reverse;gap:2px}
.seg{width:100%;border-radius:0}
.stack .seg:last-child{border-radius:4px 4px 0 0}
.sval{font-size:24px;font-weight:600;margin-bottom:10px}
.slab{font-size:24px;color:#5b616b;margin-top:12px}
.legend{display:flex;flex-direction:column;gap:14px}
.legend.row{flex-direction:row;flex-wrap:wrap;gap:12px 32px}
.lg{font-size:24px;display:flex;align-items:center;gap:12px}
.lg i{display:inline-block;width:24px;height:24px;border-radius:4px}
table{border-collapse:collapse;width:100%;font-size:24px}
th{text-align:left;font-weight:600;color:#5b616b;border-bottom:2px solid #14161a;padding:10px 14px}
td{padding:10px 14px;border-bottom:1px solid #e4e4de}
.num{text-align:right;font-variant-numeric:tabular-nums}
tr.tot td{font-weight:600;border-top:2px solid #14161a}
.bt td{padding:8px 14px}
.vcell{width:620px}
.axis{display:block;text-align:center;font-weight:400}
.vbar{height:26px;border-radius:4px}
.vbar.over{background:#ec4647}.vbar.under{background:#00b894}.vbar.near{background:#8a8f98}
.bridge{display:flex;flex-direction:column;gap:14px}
.brow{display:flex;align-items:center;gap:24px}
.blab{width:440px;font-size:24px;color:#3d424a}
.btrack{width:1000px;height:44px;background:#f0f0ea;border-radius:4px}
.bseg{height:44px;border-radius:4px}
.bseg.base{background:#14161a}.bseg.up{background:#ec4647}.bseg.down{background:#00b894}
.bval{font-size:24px;font-weight:600;width:160px}
.hbar{display:flex;gap:2px;height:72px;border-radius:8px;overflow:hidden;margin-bottom:40px}
.bcards{display:flex;gap:24px}
.bcard{flex:1;display:flex;flex-direction:column;gap:8px}
.bcard i{display:block;width:48px;height:8px;border-radius:4px}
.bcard h3{font-size:24px;margin:0}
.bcard p{font-size:24px;color:#5b616b}
.bcard .big2{color:#14161a;font-size:48px}
.at td,.at th{padding:12px 14px}
.ugrid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:28px}
.ucard{background:#fff;border:2px solid #e4e4de;border-radius:16px;padding:28px 32px;display:flex;flex-direction:column;gap:8px}
.chg{font-size:24px;color:#5b616b}
.chg.good{color:#0a7a4a}.chg.bad{color:#c0262a}
.srow{display:flex;align-items:center;gap:24px;margin-bottom:18px}
.slab2{width:430px;font-size:24px;color:#3d424a}
.strack{position:relative;width:400px;height:36px}
.sbar{height:36px;background:#00b894;border-radius:4px}
.stick{position:absolute;top:-6px;width:4px;height:48px;background:#14161a}
.sv{font-size:24px;font-weight:600;white-space:nowrap}
.sc td{padding:14px}
.st{font-weight:600}
.st.ok{color:#0a7a4a}.st.off{color:#c0262a}
.qlist{display:grid;grid-template-columns:1fr 1fr;gap:48px 64px}
.q{border-left:6px solid #b8f5d0;padding:8px 0 8px 28px}
.q h3{color:#b8f5d0;font-size:40px;margin-bottom:16px}
.q p{font-size:32px;color:#dfe2e6}
.qlist{gap:80px 96px!important;margin-top:24px}
.tchart .stack,.cchart .stack{width:70%}
aside{display:none}
"""

DECK = {"v": 5, "createdOnFiles": {"v": 1, "at": "2026-12-12T23:19:32Z"}, "lists": "css",
        "format": {"v": 1, "shared": ["project/deck.css"]}, "title": "Monthly spend review, November 2026", "order": ORDER,
        "sections": {"s1": {"description": "Headline, trend and budget", "start": "cover"},
                     "s2": {"description": "Drivers, contracts, anomalies and AI", "start": "drivers"},
                     "s3": {"description": "Unit costs, savings, scorecard and outlook", "start": "units"},
                     "s4": {"description": "Asks for Finance leadership", "start": "asks"},
                     "s5": {"description": "Client appendix and method", "start": "client-bfd"}},
        "cover": "cover",
        "faces": {"space-grotesk": {"family": "Space Grotesk", "href": "https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300..700&display=swap"},
                  "inter": {"family": "Inter", "href": "https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap"}},
        "designSystems": []}

if OUT.exists():
    shutil.rmtree(OUT / "slides", ignore_errors=True)
(OUT / "slides").mkdir(parents=True, exist_ok=True)
(OUT / "deck.json").write_text(json.dumps(DECK))
(OUT / "deck.css").write_text(CSS)
for sid, html in slides.items():
    (OUT / "slides" / f"{sid}.html").write_text(html)
print(f"wrote {len(slides)} slides to {OUT}; Nov {k(total)}, vs budget {pct(vs_bud, 1, True)}, Dec outlook {k(dec_adj)}")
