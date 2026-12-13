#!/usr/bin/env python3
"""Excel workbook for the budgeting and forecasting section. Formulas are live; inputs are blue.
Usage: python3 forecasting/export_workbook.py /mnt/project-files/finops"""
import json, sys
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
D = json.loads((ROOT / "forecasting/output/forecast_data.json").read_text())
wb = Workbook()
H = Font(bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor="0B3A22")
MINT = PatternFill("solid", fgColor="B8F5D0"); BLUE = Font(color="1F4FB8"); B = Font(bold=True)
USD = '"$"#,##0;[Red]-"$"#,##0'; PCT = '0.0%;[Red]-0.0%'
RED = PatternFill("solid", fgColor="FDE2E2"); AMB = PatternFill("solid", fgColor="FFF1D6"); GRN = PatternFill("solid", fgColor="E6F4EA")
thin = Border(bottom=Side(style="thin", color="E4E6E8"))


def sheet(title, cols, widths=None, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.append(cols)
    for i, c in enumerate(cols, 1):
        cell = ws.cell(1, i); cell.font = H; cell.fill = HF; cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[L(i)].width = (widths or {}).get(c, max(11, min(40, len(c) + 4)))
    ws.freeze_panes = "B2"
    return ws


def table(ws, name, ncols, nrows):
    t = Table(displayName=name, ref=f"A1:{L(ncols)}{nrows + 1}")
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws.add_table(t)


def wrap(ws, cols):
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.column in cols:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            else:
                c.alignment = Alignment(vertical="top")


# ---- README ----
ws = wb.active; ws.title = "README"
S = D["summary"]
lines = [
    ("FinOps budgeting, forecasting and cost optimization", B),
    ("Real Nava programs, award ids, pricing and period-of-performance dates from USAspending (pulled 2026-12-12).", None),
    ("SYNTHETIC: all spend, the FY27 budget plan, roadmap drivers, ODC ceilings, risks and savings estimates.", Font(bold=True, color="C62828")),
    (f"Actuals through {S['as_of']} close. Fiscal year = federal FY27 (Oct 2026 to Sep 2027).", None),
    ("", None),
    ("Sheets", B),
    ("Summary: headline numbers, all formulas pointing at the other sheets.", None),
    ("Contract BvA: FY27 budget to actual and estimate at completion (EAC) by program. Blue cells are inputs; black cells are formulas.", None),
    ("FY27 Budget: monthly budget plan by program (Oct-Nov from reference/budgets.csv, Dec-Sep synthetic plan).", None),
    ("Forecast: portfolio actual, budget and four scenarios by month; base forecast by program by month.", None),
    ("Roadmap Drivers: each roadmap item or usage driver turned into a monthly cost delta.", None),
    ("ODC Ceilings: T&M other-direct-cost ceiling burn and runway (direct tagged cloud and token only).", None),
    ("Risk Register: exposure = likelihood x FY27 impact, with early-warning triggers and corrective actions.", None),
    ("Savings Backlog: open tracker items plus new opportunities, prioritized by risk-adjusted annual savings / effort.", None),
    ("Early Warnings, Accuracy, Realized Savings: monitoring rules, backtest accuracy, savings already in the actuals.", None),
    ("", None),
    ("Rebuild: python3 forecasting/build_forecast.py . && python3 forecasting/export_workbook.py .", None),
]
for i, (t, f) in enumerate(lines, 1):
    c = ws.cell(i, 1, t)
    if f: c.font = f
ws["A1"].font = Font(bold=True, size=14); ws.column_dimensions["A"].width = 120

# ---- Contract BvA ----
cols = ["Program", "Award id", "Pricing", "Billability", "PoP current end", "Overrun borne by", "FY27 budget", "YTD budget",
        "YTD actual", "YTD variance", "Nov vs budget", "EAC low", "EAC base", "EAC high", "EAC managed",
        "Variance at completion", "EAC vs budget", "Status"]
ws = sheet("Contract BvA", cols, {"Program": 26, "Overrun borne by": 26, "Billability": 24})
for i, b in enumerate(D["bva"], 2):
    ws.append([b["short"], b["award_id"], b["pricing"], b["billability"], b["pop_current_end"], b["overrun_borne_by"],
               b["fy27_budget"], b["ytd_budget"], b["ytd_actual"], f"=I{i}-H{i}",
               b["nov_vs_budget_pct"] if b["nov_vs_budget_pct"] != "" else None,
               b["eac_low"], b["eac_base"], b["eac_high"], b["eac_managed"], f"=G{i}-M{i}",
               f'=IF(G{i}=0,"",M{i}/G{i}-1)',
               f'=IF(G{i}=0,"No budget",IF(OR(Q{i}>0.05,K{i}>0.15),"Red",IF(OR(Q{i}>0,K{i}>0.05),"Amber","Green")))'])
    for c in (7, 8, 9, 11, 12, 13, 14, 15):
        ws.cell(i, c).font = BLUE
n = len(D["bva"]); t = n + 2
ws.append(["Total", "", "", "", "", ""] + [f"=SUM({L(c)}2:{L(c)}{n + 1})" if c not in (11, 17, 18) else "" for c in range(7, 19)])
ws.cell(t, 17, f"=M{t}/G{t}-1")
for c in range(1, 19): ws.cell(t, c).font = B
for r in range(2, t + 1):
    for c in (7, 8, 9, 10, 12, 13, 14, 15, 16): ws.cell(r, c).number_format = USD
    for c in (11, 17): ws.cell(r, c).number_format = PCT
for txt, fill in (("Red", RED), ("Amber", AMB), ("Green", GRN)):
    ws.conditional_formatting.add(f"R2:R{n + 1}", CellIsRule(operator="equal", formula=[f'"{txt}"'], fill=fill))
wrap(ws, {6})

# ---- FY27 Budget ----
progs = [b["project"] for b in D["bva"] if b["project"] != "Unallocated"]
names = D["names"]
ws = sheet("FY27 Budget", ["Program"] + D["fy27"] + ["FY27 total", "Source"], {"Program": 24, "Source": 40})
bp = {(r["project"], r["month"]): r["budget_usd"] for r in D["budget_plan"]}
for i, p in enumerate(progs, 2):
    ws.append([names[p]] + [bp[(p, m)] for m in D["fy27"]] + [f"=SUM(B{i}:M{i})", "Oct-Nov: reference/budgets.csv; Dec-Sep: synthetic plan"])
    for c in range(2, 14): ws.cell(i, c).font = BLUE
t = len(progs) + 2
ws.append(["Total"] + [f"=SUM({L(c)}2:{L(c)}{t - 1})" for c in range(2, 15)])
for r in range(2, t + 1):
    for c in range(2, 15): ws.cell(r, c).number_format = USD
for c in range(1, 15): ws.cell(t, c).font = B

# ---- Forecast ----
ws = sheet("Forecast", ["Month", "Actual", "Budget", "Low", "Base", "High", "Managed", "Base vs budget", "Managed vs budget"])
for i, r in enumerate(D["portfolio"], 2):
    ws.append([r["month"], r["actual"], r["budget"], r["low"], r["base"], r["high"], r["managed"],
               f'=IF(OR(C{i}="",E{i}=""),"",E{i}-C{i})', f'=IF(OR(C{i}="",G{i}=""),"",G{i}-C{i})'])
    for c in range(2, 10): ws.cell(i, c).number_format = USD
r0 = len(D["portfolio"]) + 4
ws.cell(r0 - 1, 1, "Base forecast by program (actuals through Nov)").font = B
months = [r["month"] for r in D["portfolio"]]
ws.cell(r0, 1, "Program").font = B
for j, m in enumerate(months, 2): ws.cell(r0, j, m).font = B
for k, p in enumerate(list(names), r0 + 1):
    ws.cell(k, 1, names[p])
    for j, row in enumerate(D["by_project"][p], 2):
        v = row["actual"] if row["actual"] is not None else row["base"]
        ws.cell(k, j, v).number_format = USD
kt = r0 + len(names) + 1
ws.cell(kt, 1, "Total").font = B
for j in range(2, len(months) + 2):
    ws.cell(kt, j, f"=SUM({L(j)}{r0 + 1}:{L(j)}{kt - 1})").number_format = USD
    ws.cell(kt, j).font = B
ws.column_dimensions["A"].width = 24

# ---- Roadmap ----
cols = ["Id", "Driver", "Program", "Driver metric", "Assumption", "In FY27 budget?", "Confidence", "Owner", "FY27 impact", "CY2027 impact"] + D["fc_months"]
ws = sheet("Roadmap Drivers", cols, {"Driver": 34, "Assumption": 60, "In FY27 budget?": 22})
for i, r in enumerate(D["roadmap"], 2):
    ws.append([r["id"], r["title"], names.get(r["project"], r["project"]), r["driver"], r["assumption"], r["in_fy27_budget"],
               r["confidence"], r["owner"], f"=SUM(K{i}:T{i})", f"=SUM(L{i}:W{i})"] + [r[m] for m in D["fc_months"]])
    for c in range(9, 11 + len(D["fc_months"])): ws.cell(i, c).number_format = USD
    for c in range(11, 11 + len(D["fc_months"])): ws.cell(i, c).font = BLUE
t = len(D["roadmap"]) + 2
ws.append(["Total", "", "", "", "", "", "", ""] + [f"=SUM({L(c)}2:{L(c)}{t - 1})" for c in range(9, 11 + len(D["fc_months"]))])
for c in range(1, 11 + len(D["fc_months"])):
    ws.cell(t, c).font = B; ws.cell(t, c).number_format = USD
ws.cell(t + 2, 1, "FY27 impact sums Dec 2026 to Sep 2027 (columns K:T); CY2027 sums Jan to Dec 2027 (L:W). Monthly cells are synthetic driver outputs.").font = Font(italic=True)
wrap(ws, {2, 5, 6})

# ---- ODC Ceilings ----
cols = ["Program", "Period", "Start", "End", "Ceiling", "Burned to date", "% burned", "Forecast at period end", "Forecast % of ceiling", "Headroom at period end", "Month ceiling exceeded", "Note"]
ws = sheet("ODC Ceilings", cols, {"Period": 32, "Note": 50})
for i, o in enumerate(D["odc"], 2):
    ws.append([o["program"], o["period"], o["start"], o["end"], o["ceiling_usd"], o["burned_to_date_usd"], f"=F{i}/E{i}",
               o["forecast_at_period_end_usd"], f"=H{i}/E{i}", f"=E{i}-H{i}", o["month_ceiling_exceeded"], o["note"]])
    for c in (5, 6, 8, 10): ws.cell(i, c).number_format = USD
    for c in (7, 9): ws.cell(i, c).number_format = PCT
    ws.cell(i, 5).font = BLUE
ws.conditional_formatting.add(f"I2:I{len(D['odc']) + 1}", CellIsRule(operator="greaterThan", formula=["1"], fill=RED))
ws.conditional_formatting.add(f"I2:I{len(D['odc']) + 1}", CellIsRule(operator="between", formula=["0.95", "1"], fill=AMB))
r = len(D["odc"]) + 4
ws.cell(r, 1, "Monthly runway (cumulative direct ODC)").font = B
ws.cell(r + 1, 1, "Program / period").font = B
ws.cell(r + 1, 2, "Month").font = B; ws.cell(r + 1, 3, "Kind").font = B; ws.cell(r + 1, 4, "Month ODC").font = B; ws.cell(r + 1, 5, "Cumulative").font = B; ws.cell(r + 1, 6, "Ceiling").font = B
rr = r + 2
for o in D["odc_series"]:
    first = rr
    for run in o["runs"]:
        ws.cell(rr, 1, f"{names[o['project']]}: {o['period']}"); ws.cell(rr, 2, run["month"]); ws.cell(rr, 3, run["kind"])
        ws.cell(rr, 4, run["usd"]).number_format = USD
        ws.cell(rr, 5, f"=SUM(D{first}:D{rr})").number_format = USD
        ws.cell(rr, 6, o["ceiling"]).number_format = USD
        rr += 1
wrap(ws, {2, 12})

# ---- Risk Register ----
cols = ["Id", "Risk", "Category", "Program", "Cause", "Likelihood", "FY27 impact", "Exposure", "RAG", "Likelihood band", "Impact band",
        "Early-warning indicator", "Trigger", "Current reading", "Corrective action", "Owner", "Due"]
ws = sheet("Risk Register", cols, {"Risk": 36, "Cause": 40, "Early-warning indicator": 30, "Trigger": 30, "Current reading": 26, "Corrective action": 50, "Owner": 22})
for i, r in enumerate(D["risks"], 2):
    ws.append([r["id"], r["title"], r["category"], names.get(r["project"], r["project"]), r["cause"], r["likelihood"], r["impact_usd"],
               f"=F{i}*G{i}", f'=IF(H{i}>=15000,"Red",IF(H{i}>=5000,"Amber","Green"))',
               f"=MIN(5,ROUNDUP(F{i}*5,0))",
               f"=IF(G{i}<5000,1,IF(G{i}<15000,2,IF(G{i}<30000,3,IF(G{i}<60000,4,5))))",
               r["indicator"], r["threshold"], r["reading"], r["action"], r["owner"], r["due"]])
    ws.cell(i, 6).number_format = "0%"; ws.cell(i, 6).font = BLUE; ws.cell(i, 7).font = BLUE
    for c in (7, 8): ws.cell(i, c).number_format = USD
n = len(D["risks"]); t = n + 2
ws.append(["Total", "", "", "", "", "", f"=SUM(G2:G{n + 1})", f"=SUM(H2:H{n + 1})"])
for c in (7, 8): ws.cell(t, c).number_format = USD; ws.cell(t, c).font = B
ws.cell(t, 1).font = B
for txt, fill in (("Red", RED), ("Amber", AMB), ("Green", GRN)):
    ws.conditional_formatting.add(f"I2:I{n + 1}", CellIsRule(operator="equal", formula=[f'"{txt}"'], fill=fill))
wrap(ws, {2, 5, 12, 13, 14, 15, 16})

# ---- Savings Backlog ----
cols = ["Rank", "Id", "Opportunity", "Source", "Program", "Owner team", "Lever", "Status", "Est. monthly", "Annual", "Confidence",
        "Risk-adj. annual", "Effort (1-3)", "Priority score", "Wave", "Target start", "FY27 savings in managed forecast", "Who benefits", "In forecast as", "Evidence"]
ws = sheet("Savings Backlog", cols, {"Opportunity": 50, "Evidence": 60, "Who benefits": 34, "Program": 24, "In forecast as": 30, "Wave": 22})
for i, b in enumerate(D["backlog"], 2):
    ws.append([b["rank"], b["id"], b["title"], b["source"], b["project"], b["owner_team"], b["lever"], b["status"], b["est_monthly_usd"],
               f"=I{i}*12", b["confidence"], f"=J{i}*K{i}", b["effort"], f"=L{i}/M{i}/1000",
               f'=IF(AND(M{i}=1,N{i}>=8),"Quick win (next 30 days)",IF(N{i}>=4,"Next quarter","Backlog"))',
               b["target_start"], b["fy27_savings_usd"], b["beneficiary"], b["in_forecast"], b["evidence"]])
    for c in (9, 10, 12, 17): ws.cell(i, c).number_format = USD
    ws.cell(i, 11).number_format = "0%"; ws.cell(i, 14).number_format = "0.0"
    for c in (9, 11, 13): ws.cell(i, c).font = BLUE
n = len(D["backlog"]); t = n + 2
ws.append(["Total", "", "", "", "", "", "", "", f"=SUM(I2:I{n + 1})", f"=SUM(J2:J{n + 1})", "", f"=SUM(L2:L{n + 1})", "", "", "", "", f"=SUM(Q2:Q{n + 1})"])
for c in (9, 10, 12, 17): ws.cell(t, c).number_format = USD; ws.cell(t, c).font = B
ws.cell(t, 1).font = B
ws.cell(t + 2, 1, "Priority score = risk-adjusted annual savings ($K) / effort. OPT ids come from curated/optimization_tracker.csv; SB ids are new opportunities found in the November FOCUS data. Utilization and seat-activity figures are synthetic.").font = Font(italic=True)
wrap(ws, {3, 18, 19, 20})

# ---- Early warnings ----
ws = sheet("Early Warnings", ["Rule", "Program", "Value", "Severity"], {"Rule": 40, "Program": 46})
for f in D["flags"]:
    ws.append([f["rule"], f["project"], f["value"], f["severity"]])
for txt, fill in (("Red", RED), ("Amber", AMB)):
    ws.conditional_formatting.add(f"D2:D{len(D['flags']) + 1}", CellIsRule(operator="equal", formula=[f'"{txt}"'], fill=fill))

# ---- Accuracy ----
ws = sheet("Accuracy", ["Month", "Forecast", "Actual", "Portfolio accuracy", "Project-weighted accuracy", "Portfolio target", "Project target"])
for i, a in enumerate(D["accuracy"], 2):
    ws.append([a["month"], a["forecast"], a["actual"], f"=1-ABS(B{i}-C{i})/C{i}", a["project_weighted_accuracy"], 0.95, 0.90])
    for c in (2, 3): ws.cell(i, c).number_format = USD
    for c in (4, 5, 6, 7): ws.cell(i, c).number_format = "0.0%"
ws.cell(len(D["accuracy"]) + 3, 1, "Source: curated/forecast_backtest.csv (one-month-ahead backtest from the reporting pipeline).").font = Font(italic=True)

# ---- Realized ----
ws = sheet("Realized Savings", ["Id", "Optimization", "Program", "Lever", "Implemented", "Est. monthly", "Nov realized", "Realized to date", "Realization rate"], {"Optimization": 60})
for i, r in enumerate(D["realized_items"], 2):
    ws.append([r["id"], r["title"], names.get(r["project"], r["project"]), r["lever"], r["implemented"], r["est"], r["last"], r["to_date"], f"=G{i}/F{i}"])
    for c in (6, 7, 8): ws.cell(i, c).number_format = USD
    ws.cell(i, 9).number_format = "0%"
n = len(D["realized_items"]); t = n + 2
ws.append(["Total", "", "", "", "", f"=SUM(F2:F{n + 1})", f"=SUM(G2:G{n + 1})", f"=SUM(H2:H{n + 1})", f"=G{t}/F{t}"])
for c in (6, 7, 8): ws.cell(t, c).number_format = USD
ws.cell(t, 9).number_format = "0%"
for c in range(1, 10): ws.cell(t, c).font = B
wrap(ws, {2})

# ---- Summary (formulas) ----
ws = wb.create_sheet("Summary", 1)
bt = len(D["bva"]) + 2
rk = len(D["risks"]) + 2
sv = len(D["backlog"]) + 2
rl = len(D["realized_items"]) + 2
rows = [
    ("FY27 technology spend: budget and forecast (synthetic)", None, None),
    ("", None, None),
    ("FY27 budget", f"='Contract BvA'!G{bt}", USD),
    ("YTD actual (Oct-Nov)", f"='Contract BvA'!I{bt}", USD),
    ("YTD variance", f"='Contract BvA'!J{bt}", USD),
    ("Base forecast (EAC)", f"='Contract BvA'!M{bt}", USD),
    ("Base vs budget", "=B6/B3-1", PCT),
    ("Low scenario EAC", f"='Contract BvA'!L{bt}", USD),
    ("High scenario EAC", f"='Contract BvA'!N{bt}", USD),
    ("Managed forecast (after savings backlog)", f"='Contract BvA'!O{bt}", USD),
    ("Managed vs budget", "=B10/B3-1", PCT),
    ("", None, None),
    ("Budget risks (count)", f"=COUNTA('Risk Register'!A2:A{rk - 1})", "0"),
    ("Red risks", f"=COUNTIF('Risk Register'!I2:I{rk - 1},\"Red\")", "0"),
    ("Expected risk exposure", f"='Risk Register'!H{rk}", USD),
    ("", None, None),
    ("Savings backlog, monthly identified", f"='Savings Backlog'!I{sv}", USD),
    ("Savings backlog, risk-adjusted annual", f"='Savings Backlog'!L{sv}", USD),
    ("Savings in FY27 managed forecast", f"=SUMIF('Savings Backlog'!S2:S{sv - 1},\"Managed scenario\",'Savings Backlog'!Q2:Q{sv - 1})", USD),
    ("Realized savings to date", f"='Realized Savings'!H{rl}", USD),
    ("Realized savings, November", f"='Realized Savings'!G{rl}", USD),
    ("", None, None),
    ("Forecast accuracy, November (portfolio)", f"=Accuracy!D{len(D['accuracy']) + 1}", "0.0%"),
]
for i, (lab, f, fmt) in enumerate(rows, 1):
    ws.cell(i, 1, lab)
    if f:
        c = ws.cell(i, 2, f); c.number_format = fmt; c.font = B
ws["A1"].font = Font(bold=True, size=14); ws["A1"].fill = MINT
ws.column_dimensions["A"].width = 44; ws.column_dimensions["B"].width = 18
ws.cell(25, 1, "Every figure on this sheet is a formula into the other sheets. Spend data is synthetic.").font = Font(italic=True)

out = ROOT / "forecasting" / "finops_budget_forecast_workbook.xlsx"
from openpyxl.workbook.properties import CalcProperties
wb.calculation = CalcProperties(fullCalcOnLoad=True)
wb.save(out)
print(out)
