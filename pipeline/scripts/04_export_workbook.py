"""
04_export_workbook.py - Finance-friendly Excel workbook from the curated data.
Usage: python3 04_export_workbook.py /mnt/project-files/finops
"""
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
f = pd.read_csv(ROOT / "curated" / "focus_unified_allocated.csv", low_memory=False)
bud = pd.read_csv(ROOT / "reference" / "budgets.csv")
proj = pd.read_csv(ROOT / "reference" / "projects.csv")
an = pd.read_csv(ROOT / "curated" / "anomalies.csv")
readme = pd.DataFrame({"About this workbook": [
    "Programs, vehicles, award ids, pricing and obligations are REAL public data (USAspending, Nava press). All spend, accounts, budgets and volumes are SYNTHETIC; unit prices approximate public list prices.",
    "Source exports: AWS CUR 2.0, Azure Cost Management (EA schema), GCP billing export, SaaS invoices, Anthropic and OpenAI usage exports.",
    "All sources are normalized to FOCUS 1.2 column names. EffectiveCost = amortized cost after commitments and credits. BilledCost = invoice view.",
    "x_Project / x_Environment / x_Team are the allocated owners. x_CostType: Direct, Shared (allocated), Unallocated.",
    "Sheets: Budget vs actual, Project x month, Domain x month, Anomalies, FOCUS monthly (aggregated line items for pivot tables).",
]})
actual = f.groupby(["x_Month", "x_Project"]).EffectiveCost.sum().reset_index()
bva = bud.merge(actual, left_on=["month", "project"], right_on=["x_Month", "x_Project"], how="outer")
bva["month"] = bva.month.fillna(bva.x_Month); bva["project"] = bva.project.fillna(bva.x_Project)
bva = bva[["month", "project", "budget_usd", "EffectiveCost"]].rename(columns={"EffectiveCost": "actual_usd"}).fillna(0)
bva["variance_usd"] = bva.actual_usd - bva.budget_usd
bva["variance_pct"] = (bva.variance_usd / bva.budget_usd).where(bva.budget_usd > 0)
bva = bva.merge(proj[["project_key", "project_name", "client", "cost_treatment"]], left_on="project", right_on="project_key", how="left").drop(columns="project_key")
pm = f.pivot_table(index="x_Project", columns="x_Month", values="EffectiveCost", aggfunc="sum", fill_value=0).round(2)
dm = f.pivot_table(index="x_SpendDomain", columns="x_Month", values="EffectiveCost", aggfunc="sum", fill_value=0).round(2)
keys = ["x_Month", "ProviderName", "x_SpendDomain", "ServiceCategory", "ServiceName", "ChargeCategory", "x_Billability", "x_Project", "x_Environment", "x_Team", "x_CostType", "x_AllocationMethod"]
fm = f.groupby(keys, dropna=False)[["ListCost", "BilledCost", "EffectiveCost", "x_InputTokens", "x_OutputTokens"]].sum().round(2).reset_index()
out = ROOT / "reports" / "finops_spend_workbook.xlsx"
with pd.ExcelWriter(out, engine="openpyxl") as xw:
    readme.to_excel(xw, sheet_name="README", index=False)
    bva.sort_values(["month", "project"]).to_excel(xw, sheet_name="Budget vs actual", index=False)
    proj.to_excel(xw, sheet_name="Programs and contracts", index=False)
    pm.to_excel(xw, sheet_name="Project x month"); dm.to_excel(xw, sheet_name="Domain x month")
    an.to_excel(xw, sheet_name="Anomalies", index=False)
    for fn, sh in [("finops_scorecard_monthly.csv", "Scorecard"), ("optimization_tracker.csv", "Optimization tracker"),
                   ("savings_realized_monthly.csv", "Savings by month"), ("forecast_backtest.csv", "Forecast accuracy")]:
        if (ROOT / "curated" / fn).exists():
            pd.read_csv(ROOT / "curated" / fn).to_excel(xw, sheet_name=sh, index=False)
    fm.to_excel(xw, sheet_name="FOCUS monthly", index=False)
    for ws in xw.book.worksheets:
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(60, max(10, max(len(str(c.value or "")) for c in col[:200]) + 2))
print("wrote", out, len(fm), "rows")
