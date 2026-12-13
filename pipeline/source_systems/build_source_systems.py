"""
build_source_systems.py
-----------------------
Fills in the source systems the FinOps pipeline touches but that scripts 01-06 do not create:
the ERP / timekeeping side (likely Deltek Costpoint at a government contractor - an ASSUMPTION),
contracts, procurement, identity, plus the API responses and delivery manifests that sit in
front of the raw billing files in raw/.

Everything written here is SYNTHETIC. It is derived from reference/, raw/ and governance/ so the
numbers tie to the rest of the portfolio (e.g. the Cost Explorer accrual equals the GL accrual).

Usage:  python3 source_systems/build_source_systems.py /mnt/project-files/finops
"""
import json, sys, random
from pathlib import Path
import pandas as pd

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT = ROOT / "source_systems"
REF, RAW, GOV = ROOT / "reference", ROOT / "raw", ROOT / "governance"
random.seed(11)

projects = pd.read_csv(REF / "projects.csv").fillna("")
teams = pd.read_csv(REF / "teams.csv")
for d in ["erp_costpoint", "contracts", "procurement", "identity", "aws", "azure", "gcp", "ai_apis"]:
    (OUT / d).mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------ ERP: project / charge-code master (Costpoint-style)
CODE = {"cms-bfd": "2041", "cms-ab2d": "2037", "cms-dmod": "2033", "hhs-grants": "2052", "va-claims-ai": "2060",
        "il-ui-portal": "3015", "ma-pfml": "3021", "shared-platform": "9100", "nava-labs": "9400", "corporate": "9900"}
rows = []
for p in projects.itertuples():
    base = CODE[p.project_key]
    ind = p.cost_treatment.startswith("Indirect")
    for lvl3, title, acct in ([("LAB", "Labor", "5000"), ("ODC", "Other direct costs - cloud, AI, tools", "5200")] if not ind else
                              [("IND", "Indirect cost objective", {"shared-platform": "6300", "nava-labs": "7400", "corporate": "8000"}[p.project_key])]):
        rows.append({
            "project_id": f"{base}.{p.project_key.upper()}.{lvl3}",
            "charge_code": f"{p.project_key.upper()}.{lvl3}",
            "project_name": f"{p.project_name} - {title}",
            "org_id": "1.01.FED" if p.client.startswith(("Centers", "HHS", "U.S.")) else ("1.02.STATE" if "State" in p.contract_vehicle or "Massachusetts" in p.project_name or "Illinois" in p.project_name else "1.09.CORP"),
            "contract_vehicle": p.contract_vehicle, "award_id": p.award_id, "pricing_type": p.pricing_type or "Indirect",
            "default_gl_account": acct, "billable": "Y" if p.billability.startswith("Billable ODC") else ("TBC" if "confirm" in p.billability else "N"),
            "status": "Active", "source": "SYNTHETIC (Costpoint-style layout; Costpoint use at Nava is ASSUMED)"})
pd.DataFrame(rows).to_csv(OUT / "erp_costpoint" / "project_charge_code_master.csv", index=False)

# ------------------------------------------------------------------ Timekeeping: labor hours by team x charge code x labor category
LCAT = {"ai-platform": ["ML Engineer III", "Software Engineer II", "Product Manager"],
        "cms-delivery": ["Software Engineer III", "Software Engineer II", "Product Manager", "Designer II"],
        "civic-grants": ["Software Engineer II", "Designer II", "Product Manager"],
        "states-delivery": ["Software Engineer II", "Designer II", "Program Manager"],
        "platform-eng": ["Site Reliability Engineer III"], "nava-labs": ["Research Engineer", "Designer II"],
        "corporate": ["Finance Analyst", "IT Administrator", "Recruiter"]}
HOURS = 152  # Nov 2026: 19 working days after Veterans Day and Thanksgiving
lab = []
for t in teams.itertuples():
    split = json.loads(t.project_split)
    cats = LCAT[t.team]
    direct_share = 0.86 if t.team not in ("platform-eng", "nava-labs", "corporate") else 0.0
    for proj, sh in split.items():
        for i, c in enumerate(cats):
            w = [0.5, 0.3, 0.2, 0.1][i] / sum([0.5, 0.3, 0.2, 0.1][:len(cats)])
            hrs = t.headcount * HOURS * sh * w
            code = f"{proj.upper()}.{'LAB' if direct_share else 'IND'}"
            lab.append({"period": "2026-11", "team": t.team, "charge_code": code, "labor_category": c,
                        "employees": round(t.headcount * sh * w), "hours": round(hrs * (direct_share or 1) , 1),
                        "timesheet_status": "Approved", "source": "SYNTHETIC"})
    if direct_share:
        for code, frac in [("OH.ADMIN", 0.06), ("PTO", 0.05), ("HOLIDAY", 0.03)]:
            lab.append({"period": "2026-11", "team": t.team, "charge_code": code, "labor_category": "All",
                        "employees": t.headcount, "hours": round(t.headcount * HOURS * frac, 1),
                        "timesheet_status": "Approved", "source": "SYNTHETIC"})
pd.DataFrame(lab).to_csv(OUT / "erp_costpoint" / "labor_hours_by_charge_code_2026-11.csv", index=False)

# ------------------------------------------------------------------ AP voucher register (what AP keys from vendor invoices)
inv = pd.read_csv(GOV / "reconciliation" / "vendor_invoices_2026-11.csv")
PO = {"AWS": ("PO-26-0112", "Usage-based, card on file via AWS invoice", "Net 30"), "Anthropic": ("", "Corporate card", "Card"),
      "Atlassian": ("PO-26-0087", "Annual subscription, billed monthly", "Net 30"), "Datadog": ("PO-26-0091", "Annual commit, billed monthly", "Net 30"),
      "GitHub": ("PO-26-0079", "Enterprise agreement, billed monthly", "Net 30"), "Google Cloud": ("PO-26-0140", "Usage-based", "Net 30"),
      "Microsoft": ("PO-26-0103", "Azure Government EA, monthly invoice", "Net 30"), "OpenAI": ("", "Usage-based, card", "Card"),
      "PagerDuty": ("PO-26-0095", "Annual subscription, billed monthly", "Net 30")}
ap = []
for r in inv.itertuples():
    po, basis, terms = PO[r.vendor]
    ap.append({"voucher_id": f"V26-{1100 + len(ap):05d}", "vendor": r.vendor, "invoice_id": r.invoice_id, "invoice_date": r.invoice_date,
               "service_period": r.period, "po_number": po, "billing_basis": basis, "terms": terms,
               "amount_usd": r.invoice_total_usd, "received_by_close": r.received_by_close,
               "coding_status": "Coded by FinOps distribution file" if r.vendor in ("AWS", "Microsoft") else "Coded by AP default account",
               "approver": "FinOps manager" if r.vendor in ("AWS", "Microsoft", "Google Cloud", "Anthropic", "OpenAI") else "IT / tool owner",
               "status": "Accrued - invoice pending" if not r.received_by_close else "Approved for payment", "source": "SYNTHETIC"})
ap.append({**ap[4], "voucher_id": f"V26-{1100 + len(ap):05d}", "status": "Duplicate - void before pay run (break R3)"})
pd.DataFrame(ap).to_csv(OUT / "erp_costpoint" / "ap_voucher_register_2026-11.csv", index=False)

# ------------------------------------------------------------------ Contracts: CLIN structure with ODC ceilings
ceil = pd.read_csv(ROOT / "forecasting" / "inputs" / "odc_ceilings.csv")
clin = []
for p in projects[projects.award_id != ""].itertuples():
    tm = p.pricing_type == "T&M"
    c = ceil[ceil.project == p.project_key]
    clin.append({"award_id": p.award_id, "project": p.project_key, "vehicle": p.contract_vehicle, "clin": "0001", "clin_type": f"Labor ({p.pricing_type or 'terms not public'})",
                 "odc_ceiling_usd": "", "billing": "Monthly invoice, hours x GSA MAS rates" if tm else ("Fixed price by milestone / monthly" if p.pricing_type == "FFP" else "To confirm"), "source": "Award id real (USAspending); CLIN layout SYNTHETIC"})
    clin.append({"award_id": p.award_id, "project": p.project_key, "vehicle": p.contract_vehicle, "clin": "0002" if tm else "n/a",
                 "clin_type": "ODC - cloud hosting, AI services, tools (cost reimbursable, no fee)" if tm else ("ODC inside fixed price (absorbed)" if p.pricing_type == "FFP" else "ODC treatment to confirm"),
                 "odc_ceiling_usd": int(c.ceiling.iloc[0]) if len(c) else "", "billing": "Monthly invoice at actual cost with backup" if tm else "Not separately billed",
                 "source": "Award id real (USAspending); CLIN layout and ceiling SYNTHETIC"})
pd.DataFrame(clin).to_csv(OUT / "contracts" / "clin_structure.csv", index=False)

# ------------------------------------------------------------------ Procurement: SaaS contract register
pd.DataFrame([
    {"vendor": "GitHub", "product": "Enterprise Cloud + Copilot Business", "term_start": "2026-04-01", "term_end": "2027-03-31", "seats_committed": 459, "billing": "Monthly in arrears", "owner": "Platform engineering", "renewal_notice_days": 60},
    {"vendor": "Atlassian", "product": "Jira + Confluence Premium", "term_start": "2026-02-01", "term_end": "2027-01-31", "seats_committed": 700, "billing": "Monthly, true-up quarterly", "owner": "IT", "renewal_notice_days": 30},
    {"vendor": "Datadog", "product": "Infra Pro, APM, Logs", "term_start": "2026-01-01", "term_end": "2026-12-31", "seats_committed": "", "billing": "Annual commit, monthly draw-down + overage", "owner": "Platform engineering", "renewal_notice_days": 90},
    {"vendor": "PagerDuty", "product": "Business", "term_start": "2026-06-01", "term_end": "2027-05-31", "seats_committed": 97, "billing": "Monthly", "owner": "Platform engineering", "renewal_notice_days": 30},
    {"vendor": "Anthropic", "product": "Claude API (Console org)", "term_start": "", "term_end": "", "seats_committed": "", "billing": "Usage-based, monthly", "owner": "AI platform / Nava Labs", "renewal_notice_days": ""},
    {"vendor": "OpenAI", "product": "API platform", "term_start": "", "term_end": "", "seats_committed": "", "billing": "Usage-based, monthly", "owner": "Nava Labs", "renewal_notice_days": ""},
]).assign(source="SYNTHETIC").to_csv(OUT / "procurement" / "saas_contract_register.csv", index=False)

# ------------------------------------------------------------------ Identity provider: seats assigned vs active (Okta-style)
pd.DataFrame([
    {"app": "Atlassian Cloud", "assigned": 706, "active_30d": 688, "deprovision_pending": 18},
    {"app": "GitHub Enterprise", "assigned": 459, "active_30d": 441, "deprovision_pending": 0},
    {"app": "GitHub Copilot", "assigned": 376, "active_30d": 342, "deprovision_pending": 0},
    {"app": "PagerDuty", "assigned": 97, "active_30d": 97, "deprovision_pending": 0},
    {"app": "Datadog", "assigned": 214, "active_30d": 168, "deprovision_pending": 0},
]).assign(as_of="2026-11-30", source="SYNTHETIC (Okta usage is an ASSUMPTION)").to_csv(OUT / "identity" / "idp_app_seat_report_2026-11.csv", index=False)

# ------------------------------------------------------------------ AWS: Cost Explorer GetCostAndUsage response (used for the month-end accrual)
cur = pd.read_csv(RAW / "aws_cur2" / "cur2_2026-11.csv")
cur["day"] = cur.line_item_usage_start_date.str[:10]
daily = cur.groupby("day").line_item_unblended_cost.sum()
res = []
for day, amt in daily.items():
    last = day == "2026-11-30"   # Cost Explorer lags ~24h: Nov 30 not in yet when the accrual is booked on Dec 1
    nxt = (pd.Timestamp(day) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    res.append({"TimePeriod": {"Start": day, "End": nxt}, "Total": {"UnblendedCost": {"Amount": "0" if last else f"{amt:.10f}", "Unit": "USD"}},
                "Groups": [], "Estimated": True})
ce = {"_note": "SYNTHETIC. Shape of `aws ce get-cost-and-usage --granularity DAILY --metrics UnblendedCost`, pulled 2026-12-01 08:00 ET from the payer account. Nov 30 is not yet populated (Cost Explorer lag), which is reconciliation break R1.",
      "GroupDefinitions": [], "ResultsByTime": res, "DimensionValueAttributes": []}
(OUT / "aws" / "cost_explorer_get_cost_and_usage_2026-11.json").write_text(json.dumps(ce, indent=1))

(OUT / "aws" / "cur2_export_manifest_2026-11.json").write_text(json.dumps({
    "_note": "SYNTHETIC example of a Data Exports CUR 2.0 manifest; field names approximate the real manifest.",
    "exportArn": "arn:aws:bcm-data-exports:us-east-1:111122223333:export/nava-cur2-daily-0b1c",
    "exportName": "nava-cur2-daily", "billingPeriod": "2026-11", "executionId": "20261202T061500Z-7f3a",
    "dataFiles": ["s3://nava-billing-exports/cur2/nava-cur2-daily/data/BILLING_PERIOD=2026-11/nava-cur2-daily-00001.csv.gz"],
    "deliveryTime": "2026-12-02T06:15:00Z", "format": "TEXT_OR_CSV", "compression": "GZIP", "overwrite": "OVERWRITE_REPORT",
    "timeGranularity": "DAILY", "includeResourceIds": True, "splitCostAllocationData": False,
    "columns": [c for c in cur.columns]}, indent=1))

# ------------------------------------------------------------------ Azure export manifest
az = pd.read_csv(RAW / "azure_cost_export" / "actual_2026-11.csv", nrows=1)
(OUT / "azure" / "cost_export_manifest_2026-11.json").write_text(json.dumps({
    "_note": "SYNTHETIC example of a Cost Management export run manifest (Azure Government EA).",
    "exportConfig": {"exportName": "nava-actualcost-daily", "resourceId": "/providers/Microsoft.Billing/billingAccounts/87654321/providers/Microsoft.CostManagement/exports/nava-actualcost-daily",
                     "dataVersion": "2024-08-01", "type": "ActualCost", "timeFrame": "MonthToDate", "granularity": "Daily"},
    "deliveryConfig": {"partitionData": True, "dataOverwriteBehavior": "OverwritePreviousReport", "fileFormat": "Csv", "compressionMode": "gzip",
                       "containerUri": "https://navabillingusgov.blob.core.usgovcloudapi.net/cost-exports",
                       "rootFolderPath": "azure-gov/nava-actualcost-daily"},
    "runInfo": {"executionType": "Scheduled", "submittedTime": "2026-12-02T03:12:44Z", "runId": "a1f2c3d4-0000-4000-8000-0000000c2611",
                "startDate": "2026-11-01", "endDate": "2026-11-30"},
    "blobs": [{"blobName": "azure-gov/nava-actualcost-daily/20261101-20261130/a1f2c3d4-0000-4000-8000-0000000c2611/part_0_0001.csv.gz", "dataRowCount": 930}],
    "columns": list(az.columns)}, indent=1))

# ------------------------------------------------------------------ GCP BigQuery table info
g = pd.read_csv(RAW / "gcp_billing_export" / "gcp_billing_2026-11.csv", nrows=1)
(OUT / "gcp" / "bigquery_billing_export_table.json").write_text(json.dumps({
    "_note": "SYNTHETIC. Where the standard usage cost export lands, and the query used to flatten it to raw/gcp_billing_export/.",
    "table": "nava-billing-admin.billing_export.gcp_billing_export_v1_01A2B3_C4D5E6_F7G8H9",
    "partitioning": "_PARTITIONTIME (daily)", "refresh": "several times a day; late rows for a month can arrive into the first days of the next",
    "extract_query": "SELECT billing_account_id, service.id, service.description, sku.id, sku.description, usage_start_time, usage_end_time, project.id, project.name, project.number, TO_JSON_STRING(labels) AS labels, TO_JSON_STRING(system_labels) AS system_labels, location.location, location.region, export_time, cost, currency, currency_conversion_rate, usage.amount, usage.unit, usage.amount_in_pricing_units, usage.pricing_unit, TO_JSON_STRING(credits) AS credits, invoice.month, cost_type, adjustment_info FROM `nava-billing-admin.billing_export.gcp_billing_export_v1_01A2B3_C4D5E6_F7G8H9` WHERE invoice.month = '202611'",
    "columns": list(g.columns)}, indent=1))

# ------------------------------------------------------------------ AI provider API responses
an = pd.read_csv(RAW / "ai_usage" / "anthropic_usage_cost.csv")
a1 = an[an.date == "2026-11-03"].groupby("workspace_name").cost_usd.sum()
(OUT / "ai_apis" / "anthropic_cost_report_response.json").write_text(json.dumps({
    "_note": "SYNTHETIC. Shape of GET /v1/organizations/cost_report?starting_at=2026-11-03T00:00:00Z&group_by[]=workspace_id (Admin API key). Amounts are decimal strings in cents in the real API; shown here in USD for readability.",
    "data": [{"starting_at": "2026-11-03T00:00:00Z", "ending_at": "2026-11-04T00:00:00Z",
              "results": [{"workspace_id": w, "description": None, "currency": "USD", "amount_usd": round(v, 2)} for w, v in a1.items()]}],
    "has_more": True, "next_page": "page_2026-11-04"}, indent=1))
oa = pd.read_csv(RAW / "ai_usage" / "openai_costs.csv")
o1 = oa[oa.start_time.str.startswith("2026-11-03")]
(OUT / "ai_apis" / "openai_costs_response.json").write_text(json.dumps({
    "_note": "SYNTHETIC. Shape of GET /v1/organization/costs?start_time=<unix>&bucket_width=1d&group_by=project_id,line_item (Admin key).",
    "object": "page", "data": [{"object": "bucket", "start_time": 1793664000, "end_time": 1793750400,
              "results": [{"object": "organization.costs.result", "amount": {"value": r.amount_value, "currency": "usd"}, "line_item": r.line_item, "project_id": r.project_id} for r in o1.itertuples()]}],
    "has_more": True, "next_page": "page_AAAAAGd..."}, indent=1))

# ------------------------------------------------------------------ Landing log: when each November file arrived and where
pd.DataFrame([
    ["AWS CUR 2.0 (final for Nov)", "AWS Data Exports -> S3 (payer / standard account linked to GovCloud)", "s3://nava-billing-exports/cur2/.../BILLING_PERIOD=2026-11/", "2026-12-02 06:15", "CSV.gz, ~2.5K rows/day aggregated here", "Daily refresh; month final after invoice"],
    ["AWS Cost Explorer pull", "Cost Explorer API (payer account)", "source_systems/aws/cost_explorer_get_cost_and_usage_2026-11.json", "2026-12-01 08:00", "JSON", "On demand (accrual)"],
    ["Azure Gov actual-cost export", "Cost Management export -> storage account (usgovcloudapi.net)", "cost-exports/azure-gov/nava-actualcost-daily/20261101-20261130/", "2026-12-02 03:12", "CSV.gz", "Daily month-to-date"],
    ["GCP billing export", "Cloud Billing -> BigQuery", "billing_export.gcp_billing_export_v1_*", "2026-12-02 06:00", "BigQuery table -> CSV extract", "Several times a day"],
    ["Anthropic cost report", "Admin API /v1/organizations/cost_report", "raw/ai_usage/anthropic_usage_cost.csv", "2026-12-01 07:00", "JSON -> CSV", "Daily pull"],
    ["OpenAI costs", "Admin API /v1/organization/costs", "raw/ai_usage/openai_costs.csv", "2026-12-01 07:00", "JSON -> CSV", "Daily pull"],
    ["GitHub, Atlassian, Datadog, PagerDuty invoices", "Vendor portals / AP inbox -> AP voucher", "raw/saas_invoices/*.csv", "2026-12-01 to 12-03", "PDF + CSV line items", "Monthly"],
    ["Datadog usage attribution", "Datadog Usage Attribution API / UI", "raw/saas_invoices/datadog_usage_attribution.csv", "2026-12-02", "CSV", "Monthly"],
    ["Timesheets (Nov)", "Timekeeping (Costpoint T&E assumed)", "source_systems/erp_costpoint/labor_hours_by_charge_code_2026-11.csv", "2026-12-01 12:00", "CSV extract", "Semi-monthly, final at close"],
    ["GL period extract", "ERP general ledger (Costpoint assumed)", "governance/reconciliation/general_ledger_2026-11.csv", "2026-12-04", "CSV extract", "At close"],
], columns=["feed", "system", "lands_at", "arrived", "format", "cadence"]).assign(source="SYNTHETIC timing").to_csv(OUT / "landing_log_2026-11.csv", index=False)
print("source_systems written to", OUT)
