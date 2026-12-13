# How to run the Nava FinOps pipeline

Everything here is synthetic spend data built around real public contract data. Run all commands from this `pipeline/` folder with Python 3.10+.

```
pip install pandas numpy openpyxl    # only extra packages needed (tour/gen.py also needs kokoro-onnx)
```

## 1. Spend data: generate, normalize, report (about 15 seconds)

```
bash scripts/run_all.sh . 2026-11
```

| Step | Script | What it does | Writes |
|---|---|---|---|
| 1 | `scripts/01_generate_mock_exports.py` | Makes synthetic billing exports in each vendor's real format (AWS CUR 2.0, Azure cost export, GCP billing export, SaaS invoices, Anthropic and OpenAI usage) | `raw/` (about 16 MB, not committed), `reference/` |
| 2 | `scripts/02_normalize_allocate.py` | Maps every source to FOCUS 1.2, allocates by tag, naming rule and account, splits shared costs, flags anomalies | `curated/focus_unified_*.csv` (about 40 MB, not committed), `curated/anomalies.csv`, `curated/monthly_summary_by_project.csv` |
| 3 | `scripts/05_optimization_scorecard.py` | Savings tracker, realized savings, forecast backtest, monthly scorecard | `curated/*.csv` |
| 4 | `scripts/03_build_reports.py` | Dashboard and month-end report | `dashboard/`, `reports/monthly_spend_report_2026-11.md` |
| 5 | `scripts/04_export_workbook.py` | Excel workbook for Finance | `reports/finops_spend_workbook.xlsx` |
| 6 | `scripts/06_build_review_deck.py` | Monthly spend review slides | `decks/monthly_spend_review/` |

Check: the run prints "Nov $138.3K, vs budget +2.0%".

## 2. Budget and forecast

```
python3 forecasting/build_forecast.py .
python3 forecasting/export_workbook.py .
```
Inputs: `forecasting/inputs/` (FY27 budget plan, roadmap drivers, ODC ceilings). Writes `forecasting/output/`, the forecast page and workbook.

## 3. Governance, controls and billing

```
python3 governance/scripts/05_governance_controls.py . 2026-11
python3 governance/scripts/06_build_page.py .
```
Writes budget alerts, reconciliation, billing backup and the governance page under `governance/`. Terraform and policy files are in `governance/iac/`.

## 4. Source-system samples and the data-flow map

```
python3 source_systems/build_source_systems.py .
python3 pipeline_map/build_samples.py .
python3 pipeline_map/build_page.py pipeline_map/samples.json
```

## 5. Public contract data (real)

`public_data/usaspending_raw/pull_awards.py` and `pull_details_agency_fy.py` pull from the USAspending.gov API (no key needed). The cleaned CSVs are in `public_data/`.

## 6. Publish to the website

From the repo root:
```
python3 tools/build_nava.py pipeline      # rebuilds docs/nava/ from this folder
python3 tools/build_hub.py                # rebuilds the home page
```
Then commit and push; Cloudflare deploys `docs/`.

Not included: the narrated tour audio (`tour/audio/`, personal prep).
