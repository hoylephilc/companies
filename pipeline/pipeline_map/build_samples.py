import json, sys, pandas as pd
R = sys.argv[1]
def s(path, cols, q=None, n=3, rename=None):
    d = pd.read_csv(f"{R}/{path}", low_memory=False)
    if q is not None: d = q(d)
    d = d[cols].head(n)
    d = d.fillna("")
    for c in d.columns:
        if d[c].dtype.kind == "f": d[c] = d[c].round(4)
    return {"path": path, "cols": cols, "rows": d.astype(str).values.tolist()}
out = {}
cur = "raw/aws_cur2/cur2_2026-11.csv"
def curpick(d):
    a = d[(d.identity_line_item_id == "0ee7e24959abcbc7342579c68ed9948e")]
    b = d[d.line_item_line_item_type == "SavingsPlanCoveredUsage"].head(1)
    c = d[(d.line_item_product_code == "AmazonBedrock") & (d.resource_tags == "{}")].head(1)
    e = d[d.line_item_line_item_type == "Credit"].head(1)
    return pd.concat([a, b, c, e])
out["aws"] = s(cur, ["bill_payer_account_id","line_item_usage_account_name","line_item_line_item_type","line_item_usage_start_date","line_item_product_code","line_item_usage_type","line_item_usage_amount","line_item_unblended_cost","savings_plan_savings_plan_effective_cost","resource_tags"], curpick, 4)
ce = json.load(open(f"{R}/source_systems/aws/cost_explorer_get_cost_and_usage_2026-11.json"))
out["ce"] = {"path": "source_systems/aws/cost_explorer_get_cost_and_usage_2026-11.json", "cols": ["TimePeriod.Start","UnblendedCost.Amount","Estimated"],
  "rows": [[r["TimePeriod"]["Start"], f'{float(r["Total"]["UnblendedCost"]["Amount"]):.2f}', str(r["Estimated"]).lower()] for r in ce["ResultsByTime"][-3:]]}
def azpick(d):
    n = d[d.Date.str.startswith("11/")]
    return pd.concat([n.head(1), n[n.MeterCategory=="SQL Database"].head(1), n[n.MeterCategory=="Foundry Models"].head(1), d[d.ChargeType == "Purchase"].head(1)])
import glob as G
pd_read = pd.read_csv
az = "raw/azure_cost_export/actual_2026-11.csv"
_orig = pd.read_csv
def _cat(path, **k):
    if path.endswith("actual_2026-11.csv"): return pd.concat([_orig(x, **k) for x in sorted(G.glob(path.replace("actual_2026-11", "actual_*")))][::-1])
    return _orig(path, **k)
pd.read_csv = _cat
out["azure"] = s(az, ["SubscriptionName","ResourceGroup","Date","MeterCategory","MeterName","Quantity","EffectivePrice","CostInBillingCurrency","ChargeType","PricingModel","Tags"], azpick, 4)
pd.read_csv = _orig
gc = "raw/gcp_billing_export/gcp_billing_2026-11.csv"
out["gcp"] = s(gc, ["project.id","service.description","sku.description","usage_start_time","usage.amount","usage.unit","cost","credits","labels","invoice.month"], lambda d: pd.concat([d.head(1), d[d.credits != "[]"].head(1)]), 2)
out["saas"] = s("raw/saas_invoices/github_invoices.csv", ["vendor","invoice_id","billing_period_start","sku","description","quantity","unit_price","amount"], lambda d: d[d.billing_period_start=="2026-11-01"])
out["saas"]["rows"] += s("raw/saas_invoices/atlassian_invoices.csv", ["vendor","invoice_id","billing_period_start","sku","description","quantity","unit_price","amount"], lambda d: d[d.billing_period_start=="2026-11-01"], 1)["rows"]
out["saas"]["rows"] += s("raw/saas_invoices/datadog_invoices.csv", ["vendor","invoice_id","billing_period_start","sku","description","quantity","unit_price","amount"], lambda d: d[d.billing_period_start=="2026-11-01"], 2)["rows"]
out["ddattr"] = s("raw/saas_invoices/datadog_usage_attribution.csv", ["month","tag_key","tag_value","infra_hosts","apm_hosts","logs_ingested_gb"], lambda d: d[d.month=="2026-11"], 4)
out["anthropic"] = s("raw/ai_usage/anthropic_usage_cost.csv", ["date","workspace_name","api_key_name","model","uncached_input_tokens","cache_read_input_tokens","output_tokens","cost_usd"], lambda d: d[d.date=="2026-11-03"], 3)
out["openai"] = s("raw/ai_usage/openai_costs.csv", ["start_time","project_name","model","input_tokens","output_tokens","num_model_requests","amount_value"], lambda d: d[d.start_time.str.startswith("2026-11-03")], 2)
E = "source_systems/erp_costpoint/"
out["chargecodes"] = s(E+"project_charge_code_master.csv", ["project_id","charge_code","org_id","award_id","pricing_type","default_gl_account","billable"], lambda d: d.iloc[[2,3,4,5,14,15]], 6)
out["labor"] = s(E+"labor_hours_by_charge_code_2026-11.csv", ["period","team","charge_code","labor_category","employees","hours"], lambda d: d[d.team=="cms-delivery"], 5)
out["ap"] = s(E+"ap_voucher_register_2026-11.csv", ["voucher_id","vendor","invoice_id","invoice_date","po_number","amount_usd","coding_status","status"], lambda d: d.iloc[[0,4,7,9]], 4)
out["gl"] = s("governance/reconciliation/general_ledger_2026-11.csv", ["journal_id","posting_date","vendor","account","account_name","charge_code","amount_usd","source"], lambda d: d.iloc[[0,2,9,13,14]], 5)
out["clin"] = s("source_systems/contracts/clin_structure.csv", ["award_id","project","vehicle","clin","clin_type","odc_ceiling_usd","billing"], lambda d: d.iloc[[2,3,4,5]], 4)
out["idp"] = s("source_systems/identity/idp_app_seat_report_2026-11.csv", ["app","assigned","active_30d","deprovision_pending","as_of"], None, 5)
out["procure"] = s("source_systems/procurement/saas_contract_register.csv", ["vendor","product","term_start","term_end","seats_committed","billing","renewal_notice_days"], None, 4)
out["acct"] = s("reference/account_map.csv", ["provider","account_id","account_name","default_project","default_env","default_team"], lambda d: d.iloc[[1,2,3,8,15]], 5)
out["tagnorm"] = s("reference/tag_normalization.csv", ["dimension","raw_value","canonical_value"], None, 5)
out["teams"] = s("reference/teams.csv", ["team","headcount","engineering_seats","oncall_users","project_split"], None, 4)
out["projects"] = s("reference/projects.csv", ["project_key","contract_vehicle","award_id","pricing_type","billability"], None, 6)
F = "curated/focus_unified_allocated.csv"
out["focus"] = s(F, ["ChargePeriodStart","ProviderName","SubAccountName","ServiceName","ChargeCategory","ListCost","BilledCost","EffectiveCost","x_SpendDomain","x_Project","x_Environment","x_AllocationMethod","x_CostType","x_Billability"],
  lambda d: pd.concat([d[(d.ChargePeriodStart=="2026-11-12")&(d.SkuId=="UGW1-Fargate-vCPU-Hours:perCPU")&(d.x_Project=="cms-ab2d")].head(1),
                       d[(d.x_Month=="2026-11")&(d.x_AllocationMethod=="Name-pattern rule")].head(1),
                       d[(d.x_Month=="2026-11")&(d.ProviderName=="GitHub")].head(2),
                       d[(d.x_Month=="2026-11")&(d.x_Project=="Unallocated")].head(1)]), 5)
out["summary"] = s("curated/monthly_summary_by_project.csv", ["x_Project","x_SpendDomain","2026-09","2026-10","2026-11"], lambda d: d[d.x_Project.isin(["cms-ab2d","cms-bfd"])], 5)
out["anoms"] = s("curated/anomalies.csv", ["provider","project","environment","service","start","excess_cost","status"], None, 4)
out["backup"] = s("governance/billing/tm_odc_billing_backup_2026-11.csv", ["award_id","x_Project","SubAccountName","ServiceName","line_items","effective_cost_usd"], lambda d: d[d.x_Project=="cms-ab2d"], 4)
out["recon"] = s("governance/reconciliation/three_way_reconciliation_2026-11.csv", ["vendor","usage_source","usage_total_usd","invoice_total_usd","gl_before_usd","adjustments_usd","gl_after_usd","breaks","status"], None, 5)
out["runway"] = s("forecasting/output/odc_ceiling_runway.csv", ["project","period","ceiling_usd","burned_to_date_usd","forecast_pct_of_ceiling","month_ceiling_exceeded"], None, 3)
out["landing"] = s("source_systems/landing_log_2026-11.csv", ["feed","system","arrived","format","cadence"], None, 10)
# row counts
import glob, os
cnt = {}
for k, pat in {"aws":"raw/aws_cur2/*.csv","azure":"raw/azure_cost_export/*.csv","gcp":"raw/gcp_billing_export/*.csv","saas":"raw/saas_invoices/*invoices.csv","anthropic":"raw/ai_usage/anthropic*.csv","openai":"raw/ai_usage/openai*.csv","focus":"curated/focus_unified_allocated.csv","direct":"curated/focus_unified_direct.csv"}.items():
    cnt[k] = sum(sum(1 for _ in open(p)) - 1 for p in glob.glob(f"{R}/{pat}"))
out["counts"] = cnt
json.dump(out, open(f"{R}/pipeline_map/samples.json","w"))
print(cnt, len(json.dumps(out)))
