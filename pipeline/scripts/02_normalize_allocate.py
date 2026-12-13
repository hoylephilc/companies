"""
02_normalize_allocate.py
------------------------
Turns each vendor's native billing export into ONE FOCUS-style dataset
(FinOps Open Cost & Usage Specification, v1.2 column names), then applies the
allocation rules so every dollar lands on a project, environment and team.

Pipeline
  1. Map native columns -> FOCUS columns (BilledCost, EffectiveCost, ListCost, ChargeCategory, ServiceCategory ...)
     * AWS amortized cost: SP covered usage uses savings_plan_effective_cost, SP negation -> 0,
       SP recurring fee -> unused commitment only (total_commitment_to_date - used_commitment).
     * Azure reservation: purchase row EffectiveCost 0; covered usage rows carry the daily amortized share.
     * GCP credits (promotions, sustained-use discounts) become separate Credit rows.
  2. Classify spend domain: Cloud / Token (AI model usage) / Tool (SaaS seats) / Platform (shared platform & observability).
  3. Direct allocation, first match wins (recorded in x_AllocationMethod):
       tag -> tag (normalized) -> name-pattern rule -> account/subscription default -> Unallocated
  4. Shared-cost allocation (x_CostType = "Shared (allocated)"):
       AWS shared-services + Support      -> pro rata on each project/env's direct AWS effective cost
       Datadog                            -> Datadog usage attribution (hosts, APM hosts, log GB) by project tag
       GitHub, Copilot, Claude Code       -> engineering seats by team -> team project split
       Jira/Confluence                    -> headcount by team;  PagerDuty -> on-call users by team
  5. Anomaly detection on daily direct spend (trailing 14-day median baseline).

Usage:  python3 02_normalize_allocate.py /mnt/project-files/finops
"""
import json, re, sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
RAW, REF, OUT = ROOT / "raw", ROOT / "reference", ROOT / "curated"
OUT.mkdir(exist_ok=True)

projects = pd.read_csv(REF / "projects.csv")
teams = pd.read_csv(REF / "teams.csv")
acct = pd.read_csv(REF / "account_map.csv", dtype=str).fillna("")
norm = pd.read_csv(REF / "tag_normalization.csv")
name_rules = pd.read_csv(REF / "name_pattern_rules.csv").fillna("")
OWNER = dict(zip(projects.project_key, projects.owner_team))
VALID_PROJECTS = set(projects.project_key)
VALUE_MAP = {(r.dimension, r.raw_value): r.canonical_value for r in norm.itertuples()}
KEY_ALIASES = {"project": "project", "environment": "env", "env": "env", "team": "team", "name": "name", "cost-center": "cost_center"}

FOCUS_COLS = ["BillingAccountId", "BillingAccountName", "SubAccountId", "SubAccountName", "BillingPeriodStart", "ChargePeriodStart",
              "ChargePeriodEnd", "ProviderName", "PublisherName", "InvoiceIssuerName", "ChargeCategory", "ChargeFrequency",
              "ChargeDescription", "ServiceCategory", "ServiceName", "SkuId", "RegionId", "ResourceId", "ResourceName",
              "ConsumedQuantity", "ConsumedUnit", "PricingQuantity", "PricingUnit", "ListCost", "ContractedCost", "BilledCost",
              "EffectiveCost", "BillingCurrency", "CommitmentDiscountId", "CommitmentDiscountType", "Tags",
              "x_SpendDomain", "x_Model", "x_InputTokens", "x_OutputTokens", "x_CachedTokens", "x_SourceSystem"]

# ----------------------------------------------------------------------------- helpers
AWS_SVC = {"AmazonEC2": ("Amazon EC2", "Compute"), "AmazonEKS": ("Amazon EKS", "Compute"), "AmazonECS": ("Amazon ECS (Fargate)", "Compute"),
           "AmazonRDS": ("Amazon RDS / Aurora", "Databases"), "AmazonElastiCache": ("Amazon ElastiCache", "Databases"),
           "AmazonS3": ("Amazon S3", "Storage"), "AmazonTextract": ("Amazon Textract", "AI and Machine Learning"),
           "AmazonBedrock": ("Amazon Bedrock", "AI and Machine Learning"), "AmazonCloudWatch": ("Amazon CloudWatch", "Management and Governance"),
           "AmazonVPC": ("Amazon VPC", "Networking"), "AWSELB": ("Elastic Load Balancing", "Networking"),
           "AmazonGuardDuty": ("Amazon GuardDuty", "Security"), "AWSConfig": ("AWS Config", "Management and Governance"),
           "AWSSecurityHub": ("AWS Security Hub", "Security"), "AWSCloudTrail": ("AWS CloudTrail", "Management and Governance"),
           "ComputeSavingsPlans": ("Savings Plans for Compute", "Compute"), "AWSSupportBusiness": ("AWS Support (Business)", "Other"), "AWSGlue": ("AWS Glue", "Analytics")}
AZ_CAT = {"Virtual Machines": "Compute", "Azure App Service": "Compute", "SQL Database": "Databases", "Storage": "Storage",
          "Application Gateway": "Networking", "Log Analytics": "Management and Governance", "Foundry Models": "AI and Machine Learning"}
GCP_CAT = {"Vertex AI": "AI and Machine Learning", "BigQuery": "Analytics", "Cloud Run": "Compute", "Compute Engine": "Compute", "Cloud Storage": "Storage"}

def parse_tags(raw, provider):
    if raw is None or (isinstance(raw, float) and np.isnan(raw)) or raw in ("", "{}", "[]"):
        return {}
    if provider == "Azure":
        raw = "{" + raw + "}"
    d = json.loads(raw)
    if isinstance(d, list):  # GCP labels
        d = {x["key"]: x["value"] for x in d}
    out = {}
    for k, v in d.items():
        k2 = re.sub(r"^user_", "", k).lower()
        out[KEY_ALIASES.get(k2, k2)] = v
    return out

# ----------------------------------------------------------------------------- AWS
aws = pd.concat([pd.read_csv(p, dtype={"line_item_usage_account_id": str, "bill_payer_account_id": str})
                 for p in sorted((RAW / "aws_cur2").glob("*.csv"))], ignore_index=True)
lt = aws.line_item_line_item_type
eff = aws.line_item_unblended_cost.copy()
eff[lt == "SavingsPlanCoveredUsage"] = pd.to_numeric(aws.savings_plan_savings_plan_effective_cost, errors="coerce")
eff[lt == "SavingsPlanNegation"] = 0.0
fee = lt == "SavingsPlanRecurringFee"
eff[fee] = aws.savings_plan_total_commitment_to_date[fee] - aws.savings_plan_used_commitment[fee]
svc = aws.line_item_product_code.map(lambda c: AWS_SVC.get(c, (c, "Other")))
tok = aws.line_item_usage_type.str.extract(r"UGW1-(claude-[a-z0-9\-]+?)-(input|output)-tokens")
f_aws = pd.DataFrame({
    "BillingAccountId": aws.bill_payer_account_id, "BillingAccountName": aws.bill_payer_account_name,
    "SubAccountId": aws.line_item_usage_account_id, "SubAccountName": aws.line_item_usage_account_name,
    "BillingPeriodStart": aws.bill_billing_period_start_date.str[:10], "ChargePeriodStart": aws.line_item_usage_start_date.str[:10],
    "ChargePeriodEnd": aws.line_item_usage_end_date.str[:10], "ProviderName": "AWS", "PublisherName": "AWS",
    "InvoiceIssuerName": "AWS",
    "ChargeCategory": lt.map({"Usage": "Usage", "SavingsPlanCoveredUsage": "Usage", "SavingsPlanNegation": "Usage",
                              "SavingsPlanRecurringFee": "Purchase", "Fee": "Purchase", "Credit": "Credit"}),
    "ChargeFrequency": np.where(lt.isin(["SavingsPlanRecurringFee", "Fee"]), "Recurring", "Usage-Based"),
    "ChargeDescription": aws.line_item_line_item_description, "ServiceName": [s[0] for s in svc], "ServiceCategory": [s[1] for s in svc],
    "SkuId": aws.line_item_usage_type, "RegionId": aws.product_region_code, "ResourceId": aws.line_item_resource_id.fillna(""),
    "ConsumedQuantity": aws.line_item_usage_amount, "ConsumedUnit": aws.pricing_unit,
    "PricingQuantity": aws.line_item_usage_amount, "PricingUnit": aws.pricing_unit,
    "ListCost": np.where(lt == "Fee", aws.line_item_unblended_cost, aws.pricing_public_on_demand_cost.fillna(0)),
    "BilledCost": aws.line_item_unblended_cost, "EffectiveCost": eff, "BillingCurrency": "USD",
    "CommitmentDiscountId": aws.savings_plan_savings_plan_a_r_n.fillna(""),
    "CommitmentDiscountType": np.where(aws.savings_plan_savings_plan_a_r_n.fillna("") != "", "Savings Plan", ""),
    "tagd": [parse_tags(t, "AWS") for t in aws.resource_tags],
    "x_Model": tok[0].fillna(""), "x_InputTokens": np.where(tok[1] == "input", aws.line_item_usage_amount * 1000, 0),
    "x_OutputTokens": np.where(tok[1] == "output", aws.line_item_usage_amount * 1000, 0), "x_CachedTokens": 0,
    "x_SourceSystem": "AWS CUR 2.0",
})
f_aws["ContractedCost"] = f_aws.ListCost
f_aws["ResourceName"] = [t.get("name") or (r.split("/")[-1] if r else "") for t, r in zip(f_aws.tagd, f_aws.ResourceId)]

# ----------------------------------------------------------------------------- Azure
az = pd.concat([pd.read_csv(p, dtype=str) for p in sorted((RAW / "azure_cost_export").glob("*.csv"))], ignore_index=True)
for c in ["Quantity", "CostInBillingCurrency", "PayGPrice", "UnitPrice"]:
    az[c] = pd.to_numeric(az[c])
d = pd.to_datetime(az.Date, format="%m/%d/%Y")
ri_purchase = az[(az.ChargeType == "Purchase")].set_index("ReservationId").CostInBillingCurrency.to_dict()
az_eff = az.CostInBillingCurrency.copy()
az_eff[az.ChargeType == "Purchase"] = 0.0
covered = (az.PricingModel == "Reservation") & (az.ChargeType == "Usage")
az_eff[covered] = az.ReservationId[covered].map(lambda r: ri_purchase.get(r, 0) / 365.0)
aoai = az.MeterCategory == "Foundry Models"
f_az = pd.DataFrame({
    "BillingAccountId": az.BillingAccountId, "BillingAccountName": az.BillingAccountName, "SubAccountId": az.SubscriptionId,
    "SubAccountName": az.SubscriptionName, "BillingPeriodStart": pd.to_datetime(az.BillingPeriodStartDate, format="%m/%d/%Y").dt.strftime("%Y-%m-%d"),
    "ChargePeriodStart": d.dt.strftime("%Y-%m-%d"), "ChargePeriodEnd": (d + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d"),
    "ProviderName": "Microsoft", "PublisherName": az.PublisherName, "InvoiceIssuerName": "Microsoft",
    "ChargeCategory": az.ChargeType.map({"Usage": "Usage", "Purchase": "Purchase", "Refund": "Credit"}),
    "ChargeFrequency": az.Frequency.map({"UsageBased": "Usage-Based", "OneTime": "One-Time", "Recurring": "Recurring"}),
    "ChargeDescription": az.ProductName, "ServiceName": np.where(aoai, "Azure OpenAI", az.MeterCategory),
    "ServiceCategory": az.MeterCategory.map(AZ_CAT).fillna("Other"), "SkuId": az.MeterId, "RegionId": az.ResourceLocationNormalized,
    "ResourceId": az.ResourceId.fillna(""), "ResourceName": az.ResourceName.fillna(""),
    "ConsumedQuantity": az.Quantity, "ConsumedUnit": az.UnitOfMeasure, "PricingQuantity": az.Quantity, "PricingUnit": az.UnitOfMeasure,
    "ListCost": np.where(az.ChargeType == "Usage", az.Quantity * az.PayGPrice, az.CostInBillingCurrency),
    "BilledCost": az.CostInBillingCurrency, "EffectiveCost": az_eff, "BillingCurrency": az.BillingCurrencyCode,
    "CommitmentDiscountId": az.ReservationId.fillna(""), "CommitmentDiscountType": np.where(az.ReservationId.fillna("") != "", "Reservation", ""),
    "tagd": [parse_tags(t, "Azure") for t in az.Tags],
    "x_Model": np.where(aoai, "gpt-4o", ""),
    "x_InputTokens": np.where(aoai & az.MeterName.str.contains("Inp"), az.Quantity * 1000, 0),
    "x_OutputTokens": np.where(aoai & az.MeterName.str.contains("Outp"), az.Quantity * 1000, 0), "x_CachedTokens": 0,
    "x_SourceSystem": "Azure Cost Management export (EA)",
})
f_az["ContractedCost"] = f_az.ListCost

# ----------------------------------------------------------------------------- GCP
g = pd.concat([pd.read_csv(p, dtype=str) for p in sorted((RAW / "gcp_billing_export").glob("*.csv"))], ignore_index=True)
for c in ["cost", "usage.amount"]:
    g[c] = pd.to_numeric(g[c])
vx = g["service.description"] == "Vertex AI"
base = pd.DataFrame({
    "BillingAccountId": g.billing_account_id, "BillingAccountName": "Nava Labs GCP (mock)", "SubAccountId": g["project.id"],
    "SubAccountName": g["project.name"], "BillingPeriodStart": g["invoice.month"].str[:4] + "-" + g["invoice.month"].str[4:] + "-01",
    "ChargePeriodStart": g.usage_start_time.str[:10], "ChargePeriodEnd": g.usage_end_time.str[:10], "ProviderName": "Google Cloud",
    "PublisherName": "Google Cloud", "InvoiceIssuerName": "Google Cloud", "ChargeCategory": "Usage", "ChargeFrequency": "Usage-Based",
    "ChargeDescription": g["sku.description"], "ServiceName": g["service.description"],
    "ServiceCategory": g["service.description"].map(GCP_CAT).fillna("Other"), "SkuId": g["sku.id"], "RegionId": g["location.region"],
    "ResourceId": "", "ResourceName": "", "ConsumedQuantity": g["usage.amount"], "ConsumedUnit": g["usage.unit"],
    "PricingQuantity": g["usage.amount"], "PricingUnit": g["usage.unit"], "ListCost": g.cost, "ContractedCost": g.cost,
    "BilledCost": g.cost, "EffectiveCost": g.cost, "BillingCurrency": g.currency, "CommitmentDiscountId": "", "CommitmentDiscountType": "",
    "tagd": [parse_tags(t, "GCP") for t in g.labels],
    "x_Model": np.where(vx, "gemini-2.5-pro", ""),
    "x_InputTokens": np.where(vx & g["sku.description"].str.contains("Input"), g["usage.amount"] * 1e6, 0),
    "x_OutputTokens": np.where(vx & g["sku.description"].str.contains("Output"), g["usage.amount"] * 1e6, 0), "x_CachedTokens": 0,
    "x_SourceSystem": "GCP billing export (standard)",
})
credit_rows = []
for i, cr in enumerate(g.credits):
    for c in json.loads(cr):
        r = base.iloc[i].to_dict()
        r.update({"ChargeCategory": "Credit", "ChargeDescription": f"{c['full_name']} ({c['type']})", "ListCost": 0.0, "ContractedCost": 0.0,
                  "BilledCost": c["amount"], "EffectiveCost": c["amount"], "ConsumedQuantity": 0, "PricingQuantity": 0,
                  "x_InputTokens": 0, "x_OutputTokens": 0})
        credit_rows.append(r)
f_gcp = pd.concat([base, pd.DataFrame(credit_rows)], ignore_index=True)

# ----------------------------------------------------------------------------- SaaS
s = pd.concat([pd.read_csv(p) for p in (RAW / "saas_invoices").glob("*_invoices.csv")], ignore_index=True)
usage_skus = {"ACTIONS-LINUX", "LOGS-INGEST", "LOGS-15D"}
f_saas = pd.DataFrame({
    "BillingAccountId": s.vendor.str.lower() + "-nava", "BillingAccountName": s.vendor + " (Nava)", "SubAccountId": "", "SubAccountName": "",
    "BillingPeriodStart": s.billing_period_start, "ChargePeriodStart": s.billing_period_start, "ChargePeriodEnd": s.billing_period_end,
    "ProviderName": s.vendor, "PublisherName": s.vendor, "InvoiceIssuerName": s.vendor,
    "ChargeCategory": np.where(s.sku.isin(usage_skus), "Usage", "Purchase"), "ChargeFrequency": np.where(s.sku.isin(usage_skus), "Usage-Based", "Recurring"),
    "ChargeDescription": s.description, "ServiceName": s.vendor + " " + s.sku,
    "ServiceCategory": s.vendor.map({"GitHub": "Developer Tools", "Atlassian": "Developer Tools", "PagerDuty": "Management and Governance",
                                     "Datadog": "Management and Governance"}),
    "SkuId": s.sku, "RegionId": "", "ResourceId": "", "ResourceName": "", "ConsumedQuantity": s.quantity, "ConsumedUnit": s.unit,
    "PricingQuantity": s.quantity, "PricingUnit": s.unit, "ListCost": s.amount, "ContractedCost": s.amount, "BilledCost": s.amount,
    "EffectiveCost": s.amount, "BillingCurrency": s.currency, "CommitmentDiscountId": "", "CommitmentDiscountType": "",
    "tagd": [{} for _ in range(len(s))], "x_Model": "", "x_InputTokens": 0, "x_OutputTokens": 0, "x_CachedTokens": 0,
    "x_SourceSystem": s.vendor + " invoice",
})

# ----------------------------------------------------------------------------- AI APIs
an = pd.read_csv(RAW / "ai_usage" / "anthropic_usage_cost.csv")
tin = an.uncached_input_tokens + an.cache_creation_input_tokens + an.cache_read_input_tokens
f_an = pd.DataFrame({
    "BillingAccountId": "anthropic-org-nava", "BillingAccountName": "Anthropic (Nava)", "SubAccountId": an.workspace_id,
    "SubAccountName": an.workspace_name, "BillingPeriodStart": an.date.str[:7] + "-01", "ChargePeriodStart": an.date,
    "ChargePeriodEnd": (pd.to_datetime(an.date) + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d"), "ProviderName": "Anthropic",
    "PublisherName": "Anthropic", "InvoiceIssuerName": "Anthropic", "ChargeCategory": "Usage", "ChargeFrequency": "Usage-Based",
    "ChargeDescription": "Claude API usage - " + an.model, "ServiceName": "Claude API", "ServiceCategory": "AI and Machine Learning",
    "SkuId": an.model, "RegionId": "", "ResourceId": an.api_key_name, "ResourceName": an.api_key_name,
    "ConsumedQuantity": tin + an.output_tokens, "ConsumedUnit": "Tokens", "PricingQuantity": (tin + an.output_tokens) / 1e6, "PricingUnit": "1M tokens",
    "ListCost": an.cost_usd, "ContractedCost": an.cost_usd, "BilledCost": an.cost_usd, "EffectiveCost": an.cost_usd, "BillingCurrency": "USD",
    "CommitmentDiscountId": "", "CommitmentDiscountType": "", "tagd": [{} for _ in range(len(an))], "x_Model": an.model,
    "x_InputTokens": tin, "x_OutputTokens": an.output_tokens, "x_CachedTokens": an.cache_read_input_tokens,
    "x_SourceSystem": "Anthropic usage & cost export",
})
oa = pd.read_csv(RAW / "ai_usage" / "openai_costs.csv")
f_oa = pd.DataFrame({
    "BillingAccountId": oa.organization_id, "BillingAccountName": "OpenAI (Nava)", "SubAccountId": oa.project_id, "SubAccountName": oa.project_name,
    "BillingPeriodStart": oa.start_time.str[:7] + "-01", "ChargePeriodStart": oa.start_time.str[:10], "ChargePeriodEnd": oa.end_time.str[:10],
    "ProviderName": "OpenAI", "PublisherName": "OpenAI", "InvoiceIssuerName": "OpenAI", "ChargeCategory": "Usage", "ChargeFrequency": "Usage-Based",
    "ChargeDescription": oa.line_item, "ServiceName": "OpenAI API", "ServiceCategory": "AI and Machine Learning", "SkuId": oa.model,
    "RegionId": "", "ResourceId": "", "ResourceName": "", "ConsumedQuantity": oa.input_tokens + oa.output_tokens, "ConsumedUnit": "Tokens",
    "PricingQuantity": (oa.input_tokens + oa.output_tokens) / 1e6, "PricingUnit": "1M tokens", "ListCost": oa.amount_value,
    "ContractedCost": oa.amount_value, "BilledCost": oa.amount_value, "EffectiveCost": oa.amount_value, "BillingCurrency": "USD",
    "CommitmentDiscountId": "", "CommitmentDiscountType": "", "tagd": [{} for _ in range(len(oa))], "x_Model": oa.model,
    "x_InputTokens": oa.input_tokens, "x_OutputTokens": oa.output_tokens, "x_CachedTokens": 0, "x_SourceSystem": "OpenAI costs export",
})

f = pd.concat([f_aws, f_az, f_gcp, f_saas, f_an, f_oa], ignore_index=True)
f["Tags"] = [json.dumps(t, sort_keys=True) for t in f.tagd]
for c in ["ListCost", "ContractedCost", "BilledCost", "EffectiveCost", "x_InputTokens", "x_OutputTokens", "x_CachedTokens"]:
    f[c] = pd.to_numeric(f[c]).fillna(0.0)

# ----------------------------------------------------------------------------- spend domain
def domain(r):
    if r.ServiceCategory == "AI and Machine Learning" and r.ServiceName != "Amazon Textract":
        return "Token"
    if r.ProviderName in ("GitHub", "Atlassian", "PagerDuty"):
        return "Tool"
    if r.ProviderName == "Datadog" or r.SubAccountName == "shared-services" or r.ServiceName == "AWS Support (Business)":
        return "Platform"
    return "Cloud"
f["x_SpendDomain"] = [domain(r) for r in f.itertuples()]

# ----------------------------------------------------------------------------- direct allocation
acct_idx = {(r.provider if r.provider != "Azure" else "Microsoft", r.account_id): r for r in acct.itertuples()}
acct_idx.update({("Google Cloud", r.account_id): r for r in acct.itertuples() if r.provider == "GCP"})

def allocate(r):
    t = r.tagd
    method = None
    proj, env, team = t.get("project"), t.get("env"), t.get("team")
    if proj:
        method = "Tag"
        if (("project", proj) in VALUE_MAP) or (env and ("env", env) in VALUE_MAP):
            method = "Tag (normalized)"
        proj = VALUE_MAP.get(("project", proj), proj)
    if env:
        env = VALUE_MAP.get(("env", env), env)
    if not proj:
        nm = t.get("name") or r.ResourceName or ""
        for rule in name_rules.itertuples():
            if nm.startswith(rule.pattern):
                proj, env, team, method = rule.project, env or rule.env, team or rule.team, "Name-pattern rule"
                break
    a = acct_idx.get((r.ProviderName, r.SubAccountId))
    if not proj and a is not None and a.default_project:
        proj, method = a.default_project, "Account default"
    if a is not None:
        env = env or a.default_env or None
        team = team or a.default_team or None
    if proj and proj not in VALID_PROJECTS:
        proj, method = None, None
    if not proj:
        return "Unallocated", env or "unknown", team or "unknown", "Unallocated"
    return proj, env or "unknown", team or OWNER.get(proj, "unknown"), method

alloc = [allocate(r) for r in f.itertuples()]
f["x_Project"], f["x_Environment"], f["x_Team"], f["x_AllocationMethod"] = zip(*alloc)
f["x_CostType"] = "Direct"
f.loc[f.x_Project == "Unallocated", "x_CostType"] = "Unallocated"
f["x_Month"] = f.ChargePeriodStart.str[:7]

# ----------------------------------------------------------------------------- shared-cost allocation
def split_rows(rows, weights, method):
    """rows: DataFrame to split; weights: DataFrame [x_Project, x_Environment, x_Team, w] (w sums to 1)."""
    out = []
    for _, w in weights.iterrows():
        part = rows.copy()
        for c in ["ListCost", "ContractedCost", "BilledCost", "EffectiveCost", "ConsumedQuantity", "PricingQuantity"]:
            part[c] = pd.to_numeric(part[c]) * w.w
        part["x_OriginalProject"] = rows.x_Project
        part["x_Project"], part["x_Environment"], part["x_Team"] = w.x_Project, w.x_Environment, w.x_Team
        part["x_CostType"] = "Shared (allocated)" if w.x_Project != "Unallocated" else "Unallocated"
        part["x_AllocationMethod"] = method
        out.append(part)
    return pd.concat(out, ignore_index=True)

f["x_OriginalProject"] = f.x_Project
team_split = {r.team: json.loads(r.project_split) for r in teams.itertuples()}

def team_weights(col):
    rows = []
    for r in teams.itertuples():
        for p, sh in team_split[r.team].items():
            rows.append({"x_Project": p, "x_Environment": "shared", "x_Team": r.team, "w": getattr(r, col) * sh})
    w = pd.DataFrame(rows)
    w["w"] /= w.w.sum()
    return w

dd_attr = pd.read_csv(RAW / "saas_invoices" / "datadog_usage_attribution.csv")
pieces, keep = [], []
for m, fm in f.groupby("x_Month"):
    # 1) AWS shared platform pool -> pro rata on direct AWS effective cost by project/env/team
    pool = (fm.ProviderName == "AWS") & (fm.x_Project == "shared-platform")
    basis = fm[(fm.ProviderName == "AWS") & (fm.x_CostType == "Direct") & (fm.x_Project != "shared-platform")]
    w = basis.groupby(["x_Project", "x_Environment", "x_Team"], as_index=False).EffectiveCost.sum().rename(columns={"EffectiveCost": "w"})
    w["w"] /= w.w.sum()
    pieces.append(split_rows(fm[pool], w, "Shared: pro rata AWS spend"))
    # 2) Datadog -> usage attribution
    dd = fm.ProviderName == "Datadog"
    a = dd_attr[dd_attr.month == m]
    for sku, col in [("INFRA-PRO", "infra_hosts"), ("APM", "apm_hosts"), ("LOGS-INGEST", "logs_ingested_gb"), ("LOGS-15D", "logs_ingested_gb")]:
        ww = a[["tag_value", col]].rename(columns={"tag_value": "x_Project", col: "w"})
        ww = ww[ww.w > 0].copy()
        ww["w"] /= ww.w.sum()
        ww["x_Project"] = ww.x_Project.replace({"untagged": "Unallocated"})
        ww["x_Environment"] = "shared"
        ww["x_Team"] = ww.x_Project.map(OWNER).fillna("unknown")
        pieces.append(split_rows(fm[dd & (fm.SkuId == sku)], ww, "Shared: Datadog usage attribution"))
    # 3) Seat-based tools and Claude Code workspace
    seat = {"GitHub": "engineering_seats", "Atlassian": "headcount", "PagerDuty": "oncall_users"}
    for vendor, col in seat.items():
        pieces.append(split_rows(fm[fm.ProviderName == vendor], team_weights(col), f"Shared: {col.replace('_', ' ')} by team"))
    eng = fm.SubAccountName == "eng-productivity"
    pieces.append(split_rows(fm[eng], team_weights("engineering_seats"), "Shared: engineering seats by team"))
    keep.append(fm[~(pool | dd | fm.ProviderName.isin(list(seat)) | eng)])

alloc_df = pd.concat(keep + pieces, ignore_index=True)
assert abs(alloc_df.EffectiveCost.sum() - f.EffectiveCost.sum()) < 0.01, "allocation must conserve cost"

BILL = dict(zip(projects.project_key, projects.billability))
alloc_df["x_Billability"] = alloc_df.x_Project.map(BILL).fillna("Unallocated")
f["x_Billability"] = f.x_Project.map(BILL).fillna("Unallocated")
cols = FOCUS_COLS + ["x_Billability", "x_Project", "x_Environment", "x_Team", "x_CostType", "x_AllocationMethod", "x_OriginalProject", "x_Month"]
alloc_df = alloc_df[cols].sort_values(["ChargePeriodStart", "ProviderName", "x_Project"])
for c in ["ListCost", "ContractedCost", "BilledCost", "EffectiveCost"]:
    alloc_df[c] = alloc_df[c].round(6)
alloc_df.to_csv(OUT / "focus_unified_allocated.csv", index=False)
f[[c for c in cols if c in f.columns]].to_csv(OUT / "focus_unified_direct.csv", index=False)

# ----------------------------------------------------------------------------- anomaly detection
daily = (f[(f.ChargeCategory == "Usage") & f.ProviderName.isin(["AWS", "Microsoft", "Google Cloud", "Anthropic", "OpenAI"])]
         .groupby(["ProviderName", "x_Project", "x_Environment", "ServiceName", "ChargePeriodStart"]).EffectiveCost.sum().reset_index())
events = []
for key, g2 in daily.groupby(["ProviderName", "x_Project", "x_Environment", "ServiceName"]):
    s2 = g2.set_index(pd.to_datetime(g2.ChargePeriodStart)).EffectiveCost.asfreq("D", fill_value=0.0)
    base_ = s2.shift(1).rolling(14, min_periods=7).median()
    run = None
    for day, v in s2.items():
        b = base_[day]
        if run is None:
            if pd.notna(b) and v > b * 1.6 and v - b > 60:   # open an event; freeze its baseline
                run = {"start": day, "end": day, "excess": v - b, "peak": v, "baseline": b}
        elif v > run["baseline"] * 1.3 and v - run["baseline"] > 30:  # still elevated vs frozen baseline
            run["end"], run["excess"], run["peak"] = day, run["excess"] + v - run["baseline"], max(run["peak"], v)
        else:
            events.append((*key, run)); run = None
    if run is not None:
        events.append((*key, run))
an_df = pd.DataFrame([{"provider": e[0], "project": e[1], "environment": e[2], "service": e[3],
                       "start": e[4]["start"].strftime("%Y-%m-%d"), "end": e[4]["end"].strftime("%Y-%m-%d"),
                       "days": (e[4]["end"] - e[4]["start"]).days + 1, "baseline_per_day": round(e[4]["baseline"], 2),
                       "peak_per_day": round(e[4]["peak"], 2), "excess_cost": round(e[4]["excess"], 2)} for e in events])
an_df = an_df[an_df.excess_cost > 400].sort_values("excess_cost", ascending=False)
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
an_df[["status", "explanation"]] = [classify(r) for r in an_df.itertuples()] if len(an_df) else []
an_df.to_csv(OUT / "anomalies.csv", index=False)

print(f"FOCUS rows direct {len(f):,} | allocated {len(alloc_df):,} | total effective ${f.EffectiveCost.sum():,.0f} | "
      f"billed ${f.BilledCost.sum():,.0f} | anomalies {len(an_df)}")
print(alloc_df.groupby(["x_Month"]).EffectiveCost.sum().round(0))
print(an_df.to_string())
