# Budgeting, forecasting and cost optimization (synthetic data)

Second duty of the FinOps Manager role: contract-level forecasts and budget-to-actual tracking, roadmap-driven cost projections, early budget-risk flags with corrective actions, and a prioritized savings backlog.

**Real:** program names, award ids, vehicles, pricing type and period-of-performance dates (USAspending, pulled 2026-12-12).
**Synthetic:** every dollar of spend, the FY27 budget plan, roadmap items, ODC ceilings, utilization and seat-activity figures, risks and savings estimates.

- Shareable page: https://claude.ai/artifact/5Z9F3EHBYGRfEdEdYP4MRj (offline copy: `finops_forecast_page.html`)
- Workbook: `finops_budget_forecast_workbook.xlsx` (live formulas; blue cells are inputs)

## Headline (November 2026 close)

| | |
|---|---|
| FY27 budget (Oct 2026 to Sep 2027) | $1.633M |
| Base forecast (EAC) | $1.713M, +4.9% (range $1.662M to $1.797M) |
| Managed forecast after the savings backlog | $1.601M, −2.0% |
| Budget risks | 11, three red, $112K expected exposure |
| Savings backlog | $28.3K a month identified, $250K a year risk-adjusted |
| Realized savings already in actuals | $9.4K in November, $31.6K to date (7 items) |
| Forecast accuracy, November | 97.4% portfolio, 93.1% project-weighted |

## How it's built

`build_forecast.py` reads `curated/` (monthly summary, FOCUS direct data, anomalies, optimization tracker, realized savings, backtest), `reference/` and `public_data/`, then:

1. **Run rate:** November allocated spend per program and category, minus the excess cost of open anomalies.
2. **Organic AI growth:** token spend grows at its observed Aug to Nov rate, capped at 3% a month.
3. **Roadmap drivers** (`inputs/roadmap_drivers.csv`): 15 items, each a volume times a unit cost or a dated price or capacity change. Examples: VA claims volume from 86K to 160K a month, the end of Medicare Open Enrollment, the DMOD dual-running migration, the Simpler Grants launch, the Copilot rollout and the Datadog renewal.
4. **Open anomalies** continue until mid-December (base) or February (high).
5. **Scenarios:** low and high scale the drivers and AI growth. Managed is base minus each open backlog item, weighted by its confidence, from its target month.
6. **Contract view:** FY27 budget, YTD, EAC and variance at completion per award. It also shows who absorbs an overrun: the client up to the ODC ceiling on T&M, Nava's margin on FFP, the indirect pool on internal work.
7. **ODC ceilings** (`inputs/odc_ceilings.csv`): only direct, tagged cloud and token spend counts against a T&M ceiling.
8. **Risk register:** exposure is likelihood times FY27 impact. Impacts come from the model where possible.
9. **Savings backlog:** open tracker items (OPT-08 to OPT-14) plus 14 new opportunities (SB-01 to SB-14) found in the November FOCUS data. Priority is risk-adjusted annual savings divided by effort. OPT-01 to OPT-07 are already realized and already in the actuals, so they're not counted again.

## Run it

```
python3 forecasting/build_forecast.py .     # outputs + page
python3 forecasting/export_workbook.py .    # Excel workbook
```

## Files

| Path | Contents |
|---|---|
| `inputs/fy27_budget_plan.csv` | Monthly FY27 budget by program (Oct and Nov from `reference/budgets.csv`, Dec to Sep synthetic) |
| `inputs/roadmap_drivers.csv`, `inputs/odc_ceilings.csv` | Synthetic assumptions, editable |
| `output/forecast_monthly.csv` | Actual plus low, base, high and managed by program, category and month |
| `output/contract_budget_to_actual.csv` | FY27 budget to actual and EAC by contract |
| `output/odc_ceiling_runway.csv` | T&M ceiling burn and the month it's exceeded |
| `output/roadmap_projection.csv` | Monthly cost delta by roadmap driver |
| `output/risk_register.csv`, `output/early_warning_flags.csv` | Risks and rule-based flags |
| `output/savings_backlog.csv` | Prioritized opportunities |
| `output/forecast_data.json` | Everything the page reads |
