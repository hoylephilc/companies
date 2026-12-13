"""
01_generate_mock_exports.py
---------------------------
Generates SYNTHETIC billing exports in each vendor's native format so the
FinOps pipeline can be built and demoed before real data access is wired up.

Everything here is mock data. Project names, account ids, subscription ids and
volumes are invented. Unit prices are approximations of public list prices
(AWS GovCloud, Azure Government, GCP, vendor price pages) and should be
replaced by the real price sheets / native exports.

Outputs (under <root>/raw and <root>/reference):
  aws_cur2/cur2_<yyyy-mm>.csv           AWS Data Exports - CUR 2.0 schema (daily)
  azure_cost_export/actual_<yyyy-mm>.csv Azure Cost Management export (EA 2024-08-01 schema, actual cost)
  gcp_billing_export/gcp_billing_<yyyy-mm>.csv  GCP standard usage cost export (flattened)
  saas_invoices/<vendor>_invoices.csv   SaaS invoice line items
  saas_invoices/datadog_usage_attribution.csv  Datadog usage attribution by tag
  ai_usage/anthropic_usage_cost.csv      Anthropic Console usage & cost export
  ai_usage/openai_costs.csv              OpenAI organization costs export
  reference/*.csv                        projects, teams, budgets, account map, business metrics

Usage:  python3 01_generate_mock_exports.py /mnt/project-files/finops
"""
import json, sys, uuid, calendar, zlib
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
RAW, REF = ROOT / "raw", ROOT / "reference"
rng = np.random.default_rng(20261201)
DAYS = pd.date_range("2026-06-01", "2026-11-30", freq="D")
MONTHS = sorted({d.strftime("%Y-%m") for d in DAYS})

def noise(sd=0.04):
    return float(max(0.5, rng.normal(1.0, sd)))

def ramp(day, a, b, start="2026-06-01", end="2026-11-30"):
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    t = min(1, max(0, (day - s) / (e - s)))
    return a + (b - a) * t

def dim(day):
    return calendar.monthrange(day.year, day.month)[1]

# ---------------------------------------------------------------------------
# Reference data (what you'd get from PMO / HR / contracts on day 1)
# ---------------------------------------------------------------------------
projects = pd.DataFrame([
    # Programs, vehicles, award ids and pricing come from public USAspending / Nava press data (see public_data/).
    # Cloud spend attached to them below is SYNTHETIC.
    # key, name, client, cost treatment, owner team, vehicle, award id, pricing, billability, public obligated $, source
    ["cms-bfd", "CMS Blue Button 2.0 & Beneficiary FHIR Data", "Centers for Medicare & Medicaid Services", "Direct - contract ODC", "cms-delivery",
     "GSA MAS 47QTCA18D008M", "75FCMC24F0041", "T&M", "Billable ODC (T&M)", 19643272, "https://www.usaspending.gov/award/CONT_AWD_75FCMC24F0041_7530_47QTCA18D008M_4732"],
    ["cms-ab2d", "CMS AB2D - Medicare claims data to Part D plans", "Centers for Medicare & Medicaid Services", "Direct - contract ODC", "cms-delivery",
     "GSA MAS 47QTCA18D008M", "75FCMC23F0009", "T&M", "Billable ODC (T&M)", 39692462, "https://www.usaspending.gov/award/CONT_AWD_75FCMC23F0009_7530_47QTCA18D008M_4732"],
    ["cms-dmod", "CMS Data Modernization (DMOD) 2.0", "Centers for Medicare & Medicaid Services", "Direct - contract ODC", "cms-delivery",
     "CMS MPSM BPA 75FCMC19A0010", "75FCMC23F0001", "FFP", "Absorbed in fixed price (FFP)", 33177928, "https://www.usaspending.gov/award/CONT_AWD_75FCMC23F0001_7530_75FCMC19A0010_7530"],
    ["hhs-grants", "Simpler Grants.gov (HHS SWIFT BPA)", "HHS Office of the Assistant Secretary for Administration", "Direct - contract ODC", "civic-grants",
     "HHS SWIFT BPA 75P00124A00012", "75P00124F37001", "FFP", "Absorbed in fixed price (FFP)", 25525546, "https://www.usaspending.gov/award/CONT_AWD_75P00124F37001_7505_75P00124A00012_7505"],
    ["va-claims-ai", "VA Disability Benefits & AI (Aquia Nava II JV)", "U.S. Department of Veterans Affairs", "Direct - contract ODC", "ai-platform",
     "VA SPRUCE IDIQ via Aquia Nava II JV", "36C10B25N00020002 / 0003", "Not public", "Billable status to confirm", 29405419, "https://www.usaspending.gov/recipient/WFCXH3WKD4K7"],
    ["il-ui-portal", "Illinois UI Claimant Portal", "Illinois Dept. of Employment Security", "Direct - contract ODC", "states-delivery",
     "State contract (IDES)", "not public", "Not public", "Billable status to confirm", 0, "https://www.navapbc.com/news/illinois-ui"],
    ["ma-pfml", "Massachusetts PFML Claims Platform", "Commonwealth of Massachusetts DFML", "Direct - contract ODC", "states-delivery",
     "State contract (DFML)", "not public", "Not public", "Billable status to confirm", 0, "https://www.navapbc.com/case-studies/becoming-premier-pfml-vendor"],
    ["shared-platform", "Shared Platform & Tooling", "Nava (internal)", "Indirect - overhead (allocated)", "platform-eng", "", "", "", "Indirect", 0, ""],
    ["nava-labs", "Nava Labs AI R&D", "Nava (internal; Gates and Google.org grants)", "Indirect - IR&D", "nava-labs", "", "", "", "Indirect", 0, ""],
    ["corporate", "Corporate IT & Security", "Nava (internal)", "Indirect - G&A", "corporate", "", "", "", "Indirect", 0, ""],
], columns=["project_key", "project_name", "client", "cost_treatment", "owner_team", "contract_vehicle", "award_id", "pricing_type",
            "billability", "public_obligated_usd", "source_url"])

teams = pd.DataFrame([
    # team, headcount, engineers (GitHub/Copilot seats), on-call users, project split.  ~700 staff in total (public figure)
    ["ai-platform", 45, 36, 10, json.dumps({"va-claims-ai": 1.0})],
    ["cms-delivery", 300, 210, 40, json.dumps({"cms-bfd": 0.35, "cms-ab2d": 0.30, "cms-dmod": 0.35})],
    ["civic-grants", 55, 40, 8, json.dumps({"hhs-grants": 1.0})],
    ["states-delivery", 170, 120, 25, json.dumps({"il-ui-portal": 0.55, "ma-pfml": 0.45})],
    ["platform-eng", 25, 25, 10, json.dumps({"shared-platform": 1.0})],
    ["nava-labs", 20, 18, 0, json.dumps({"nava-labs": 1.0})],
    ["corporate", 85, 10, 4, json.dumps({"corporate": 1.0})],
], columns=["team", "headcount", "engineering_seats", "oncall_users", "project_split"])

# Account / subscription / project -> default ownership (fallback when tags are missing)
account_map = pd.DataFrame([
    ["AWS", "210000000001", "va-claims-ai-prod", "va-claims-ai", "prod", "ai-platform"],
    ["AWS", "210000000002", "cms-bfd-prod", "cms-bfd", "prod", "cms-delivery"],
    ["AWS", "210000000003", "nonprod-shared", "", "", ""],          # shared sandbox: tags required
    ["AWS", "210000000004", "shared-services", "shared-platform", "shared", "platform-eng"],
    ["AWS", "210000000005", "cms-ab2d-prod", "cms-ab2d", "prod", "cms-delivery"],
    ["AWS", "210000000006", "cms-dmod-prod", "cms-dmod", "prod", "cms-delivery"],
    ["AWS", "210000000007", "hhs-simpler-grants-prod", "hhs-grants", "prod", "civic-grants"],
    ["Azure", "6f1c2a10-0000-4000-8000-00000000a001", "IL-UI-Prod", "il-ui-portal", "prod", "states-delivery"],
    ["Azure", "6f1c2a10-0000-4000-8000-00000000a002", "IL-UI-NonProd", "il-ui-portal", "dev", "states-delivery"],
    ["Azure", "6f1c2a10-0000-4000-8000-00000000b001", "MA-PFML-Prod", "ma-pfml", "prod", "states-delivery"],
    ["Azure", "6f1c2a10-0000-4000-8000-00000000b002", "MA-PFML-NonProd", "ma-pfml", "dev", "states-delivery"],
    ["GCP", "nava-labs-genai", "nava-labs-genai", "nava-labs", "dev", "nava-labs"],
    ["GCP", "nava-labs-sandbox", "nava-labs-sandbox", "nava-labs", "dev", "nava-labs"],
    ["Anthropic", "wrkspc_navalabs", "nava-labs-rnd", "nava-labs", "dev", "nava-labs"],
    ["Anthropic", "wrkspc_vaeval", "va-claims-ai-eval", "va-claims-ai", "staging", "ai-platform"],
    ["Anthropic", "wrkspc_engprod", "eng-productivity", "", "shared", ""],  # allocated by eng seats
    ["OpenAI", "proj_labs_eval", "labs-model-eval", "nava-labs", "dev", "nava-labs"],
    ["OpenAI", "proj_ma_search", "ma-pfml-policy-search-poc", "ma-pfml", "dev", "states-delivery"],
], columns=["provider", "account_id", "account_name", "default_project", "default_env", "default_team"])

# Business volume drivers (unit economics)
claims_month = {"2026-06": 52000, "2026-07": 58000, "2026-08": 64000, "2026-09": 70000, "2026-10": 77000, "2026-11": 86000}
bfd_calls = {"2026-06": 41.0, "2026-07": 42.5, "2026-08": 44.0, "2026-09": 47.0, "2026-10": 71.0, "2026-11": 88.0}  # Blue Button API calls, millions
ab2d_claims = {"2026-06": 610, "2026-07": 640, "2026-08": 655, "2026-09": 690, "2026-10": 720, "2026-11": 745}  # claims records delivered, millions
il_claims = {"2026-06": 61000, "2026-07": 64000, "2026-08": 58000, "2026-09": 55000, "2026-10": 57000, "2026-11": 63000}
md_apps = {"2026-06": 41000, "2026-07": 42500, "2026-08": 44000, "2026-09": 43800, "2026-10": 45200, "2026-11": 46900}

def daily_share(day):
    # weekday-weighted share of the month's volume
    days = pd.date_range(day.replace(day=1), periods=dim(day))
    w = np.array([1.0 if d.weekday() < 5 else 0.35 for d in days])
    return (1.0 if day.weekday() < 5 else 0.35) / w.sum()

def claims_today(day):
    return claims_month[day.strftime("%Y-%m")] * daily_share(day)

# ---------------------------------------------------------------------------
# AWS  - CUR 2.0 (Data Exports).  GovCloud us-gov-west-1 (usage type prefix UGW1-)
# ---------------------------------------------------------------------------
PAYER, PAYER_NAME = "111122223333", "Nava GovCloud Org (mock)"
ACCT_NAMES = dict(zip(account_map.account_id, account_map.account_name))
SP_ARN = "arn:aws-us-gov:savingsplans::210000000004:savingsplan/5f2e8c1a-mock-cms-compute-sp"
SP_COMMIT_HR, M6I4XL_OD, M6I4XL_SP = 4.40, 0.968, 0.703

aws_rows = []
def aws(day, acct, product, family, usage_type, operation, resource, amount, rate, unit, tags,
        desc, line_type="Usage", itype="", region="us-gov-west-1", od_rate=None, **extra):
    start = day.strftime("%Y-%m-%dT00:00:00Z")
    end = (day + pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
    cost = round(amount * rate, 8)
    od_rate = rate if od_rate is None else od_rate
    bp_start = day.replace(day=1)
    row = {
        "bill_bill_type": "Anniversary",
        "bill_billing_entity": "AWS",
        "bill_billing_period_start_date": bp_start.strftime("%Y-%m-%dT00:00:00Z"),
        "bill_billing_period_end_date": (bp_start + pd.offsets.MonthBegin(1)).strftime("%Y-%m-%dT00:00:00Z"),
        "bill_invoice_id": f"GOV{bp_start.strftime('%Y%m')}0417",
        "bill_invoicing_entity": "Amazon Web Services, Inc.",
        "bill_payer_account_id": PAYER,
        "bill_payer_account_name": PAYER_NAME,
        "identity_line_item_id": uuid.UUID(int=int(rng.integers(0, 2**63)) << 64 | int(rng.integers(0, 2**63))).hex,
        "identity_time_interval": f"{start}/{end}",
        "line_item_usage_account_id": acct,
        "line_item_usage_account_name": ACCT_NAMES[acct],
        "line_item_line_item_type": line_type,
        "line_item_usage_start_date": start,
        "line_item_usage_end_date": end,
        "line_item_product_code": product,
        "line_item_usage_type": usage_type,
        "line_item_operation": operation,
        "line_item_availability_zone": (region + "a") if family in ("Compute Instance", "Database Instance") else "",
        "line_item_resource_id": resource,
        "line_item_usage_amount": round(amount, 6),
        "line_item_normalization_factor": "",
        "line_item_currency_code": "USD",
        "line_item_unblended_rate": rate,
        "line_item_unblended_cost": cost,
        "line_item_blended_rate": rate,
        "line_item_blended_cost": cost,
        "line_item_net_unblended_cost": cost,
        "line_item_line_item_description": desc,
        "line_item_legal_entity": "Amazon Web Services, Inc.",
        "pricing_public_on_demand_rate": od_rate,
        "pricing_public_on_demand_cost": round(amount * od_rate, 8) if line_type in ("Usage", "SavingsPlanCoveredUsage") else 0.0,
        "pricing_term": "OnDemand" if line_type == "Usage" else "",
        "pricing_unit": unit,
        "product_servicecode": product,
        "product_product_family": family,
        "product_region_code": region,
        "product_instance_type": itype,
        "savings_plan_savings_plan_a_r_n": "",
        "savings_plan_savings_plan_rate": "",
        "savings_plan_savings_plan_effective_cost": "",
        "savings_plan_used_commitment": "",
        "savings_plan_total_commitment_to_date": "",
        "savings_plan_recurring_commitment_for_billing_period": "",
        "resource_tags": json.dumps(tags) if tags else "{}",
        "cost_category": "{}",
    }
    row.update(extra)
    aws_rows.append(row)

def tag(project=None, env=None, team=None, name=None, **kw):
    t = {}
    if project: t["user_project"] = project
    if env: t["user_env"] = env
    if team: t["user_team"] = team
    if name: t["user_name"] = name
    t.update(kw)
    return t

def eks_nodes(day, acct, cluster, n, itype, rate, tags):
    for i in range(n):
        rid = f"arn:aws-us-gov:ec2:us-gov-west-1:{acct}:instance/i-0{zlib.crc32(f"{cluster}{i}".encode()) * 7919:015x}"
        aws(day, acct, "AmazonEC2", "Compute Instance", f"UGW1-BoxUsage:{itype}", "RunInstances", rid,
            24, rate, "Hrs", tags, f"${rate} per On Demand Linux {itype} Instance Hour", itype=itype)

for day in DAYS:
    m = day.strftime("%Y-%m")
    c = claims_today(day)
    # ---------------- VA claims AI - prod -----------------------------------
    A = "210000000001"
    tv = tag("va-claims-ai", "prod", "ai-platform")
    aws(day, A, "AmazonEKS", "Compute", "UGW1-AmazonEKS-Hours:perCluster", "CreateOperation",
        f"arn:aws-us-gov:eks:us-gov-west-1:{A}:cluster/va-claims-prod", 24, 0.10, "Hrs", tv, "Amazon EKS cluster usage")
    eks_nodes(day, A, "va-claims-prod", 3 if day < pd.Timestamp("2026-09-01") else 4, "m6i.2xlarge", 0.484, tv)
    for i in range(2):
        aws(day, A, "AmazonRDS", "Database Instance", "UGW1-InstanceUsage:db.r6g.xlarge", "CreateDBInstance:0021",
            f"arn:aws-us-gov:rds:us-gov-west-1:{A}:cluster:va-claims-aurora-{i}", 24, 0.62, "Hrs", tv,
            "Aurora PostgreSQL db.r6g.xlarge instance hour", itype="db.r6g.xlarge")
    gb = ramp(day, 8000, 15000)
    aws(day, A, "AmazonS3", "Storage", "UGW1-TimedStorage-ByteHrs", "PutObject",
        "va-claims-evidence-docs-prod", gb / dim(day), 0.039, "GB-Mo", tv, "S3 Standard storage")
    aws(day, A, "AmazonTextract", "OCR", "UGW1-DetectDocumentText-Pages", "DetectDocumentText", "",
        c * 8 * noise(), 0.0018, "Pages", tv, "Textract DetectDocumentText page")
    # Bedrock: Haiku triages every claim, Sonnet handles ~30% complex claims.
    spike = 5.2 if pd.Timestamp("2026-10-14") <= day <= pd.Timestamp("2026-10-17") else 1.0
    for model, rin, rout, share, tin, tout in [("claude-haiku-4-5", 0.001, 0.005, 1.0, 6000, 300),
                                               ("claude-sonnet-4-6", 0.003, 0.015, 0.30, 12000, 1200)]:
        mult = spike if "sonnet" in model else 1.0
        kin, kout = c * share * tin / 1000 * mult * noise(), c * share * tout / 1000 * mult * noise()
        aws(day, A, "AmazonBedrock", "Amazon Bedrock", f"UGW1-{model}-input-tokens", "InvokeModelInference", "",
            kin, rin, "1K tokens", {}, f"Bedrock {model} input tokens per 1K")
        aws(day, A, "AmazonBedrock", "Amazon Bedrock", f"UGW1-{model}-output-tokens", "InvokeModelInference", "",
            kout, rout, "1K tokens", {}, f"Bedrock {model} output tokens per 1K")
    aws(day, A, "AmazonCloudWatch", "Data Payload", "UGW1-DataProcessing-Bytes", "PutLogEvents", "",
        38 * noise(0.1), 0.63, "GB", tv, "CloudWatch Logs ingestion")
    aws(day, A, "AmazonVPC", "NAT Gateway", "UGW1-NatGateway-Hours", "NatGateway",
        f"arn:aws-us-gov:ec2:us-gov-west-1:{A}:natgateway/nat-0va1", 48, 0.054, "Hrs", tv, "NAT Gateway hour")
    # ---------------- CMS Medicare Plan Finder - prod -----------------------
    B = "210000000002"
    tc = tag("cms-bfd", "prod", "cms-delivery")
    oe = 1.9 if pd.Timestamp("2026-10-15") <= day else (1.15 if day >= pd.Timestamp("2026-10-01") else 1.0)
    vcpu = 1500 * oe * (1.0 if day.weekday() < 5 else 0.8) * noise()
    aws(day, B, "AmazonECS", "Compute", "UGW1-Fargate-vCPU-Hours:perCPU", "FargateTask", f"arn:aws-us-gov:ecs:us-gov-west-1:{B}:service/bfd-prod/fhir-api",
        vcpu, 0.04945, "hours", tc, "Fargate vCPU hour")
    aws(day, B, "AmazonECS", "Compute", "UGW1-Fargate-GB-Hours", "FargateTask", f"arn:aws-us-gov:ecs:us-gov-west-1:{B}:service/bfd-prod/fhir-api",
        vcpu * 4, 0.00543, "hours", tc, "Fargate GB hour")
    for i in range(6):  # covered by the Compute Savings Plan
        rid = f"arn:aws-us-gov:ec2:us-gov-west-1:{B}:instance/i-0cmslegacy{i:05d}"
        aws(day, B, "AmazonEC2", "Compute Instance", "UGW1-BoxUsage:m6i.4xlarge", "RunInstances", rid, 24, M6I4XL_OD, "Hrs", tc,
            "Savings Plan covered usage m6i.4xlarge", line_type="SavingsPlanCoveredUsage", itype="m6i.4xlarge",
            savings_plan_savings_plan_a_r_n=SP_ARN, savings_plan_savings_plan_rate=M6I4XL_SP,
            savings_plan_savings_plan_effective_cost=round(24 * M6I4XL_SP, 6))
        aws(day, B, "AmazonEC2", "Compute Instance", "UGW1-BoxUsage:m6i.4xlarge", "RunInstances", rid, 24, -M6I4XL_OD, "Hrs", tc,
            f"SavingsPlanNegation used by AccountId : {B} and UsageSku : UGW1-BoxUsage:m6i.4xlarge",
            line_type="SavingsPlanNegation", itype="m6i.4xlarge", savings_plan_savings_plan_a_r_n=SP_ARN)
    aws(day, B, "AmazonRDS", "Database Instance", "UGW1-Multi-AZUsage:db.r6i.4xlarge", "CreateDBInstance:0014",
        f"arn:aws-us-gov:rds:us-gov-west-1:{B}:db:bfd-prod-pg", 24, 4.04, "Hrs", tc, "RDS PostgreSQL Multi-AZ db.r6i.4xlarge", itype="db.r6i.4xlarge")
    for i in range(2):
        aws(day, B, "AmazonElastiCache", "Cache Instance", "UGW1-NodeUsage:cache.r6g.large", "CreateCacheCluster:0002",
            f"arn:aws-us-gov:elasticache:us-gov-west-1:{B}:cluster:bfd-redis-{i}", 24, 0.25, "Hrs", tc, "ElastiCache cache.r6g.large node hour")
    aws(day, B, "AWSELB", "Load Balancer-Application", "UGW1-LCUUsage", "LoadBalancing:Application",
        f"arn:aws-us-gov:elasticloadbalancing:us-gov-west-1:{B}:loadbalancer/app/bfd-prod", 900 * oe * noise(), 0.009, "LCU-Hrs", tc, "ALB LCU hour")
    aws(day, B, "AmazonS3", "Storage", "UGW1-TimedStorage-ByteHrs", "PutObject", "bfd-fhir-exports-prod", 6200 / dim(day), 0.039, "GB-Mo", tc, "S3 Standard storage")
    aws(day, B, "AmazonCloudWatch", "Data Payload", "UGW1-DataProcessing-Bytes", "PutLogEvents", "", 55 * oe * noise(0.1) * (0.75 if day >= pd.Timestamp("2026-11-01") else 1.0), 0.63, "GB", tc, "CloudWatch Logs ingestion")
    # ---------------- Other CMS / HHS programs (generic app stacks) -------
    for acct_, key_, team_, vcpu0, s3tb, rds_rate, rds_type, logs0, glue in [
            ("210000000005", "cms-ab2d", "cms-delivery", 2600, 140, 4.04, "db.r6i.4xlarge", 40, 0),
            ("210000000006", "cms-dmod", "cms-delivery", 1400, 30, 2.02, "db.r6i.2xlarge", 25, 120),
            ("210000000007", "hhs-grants", "civic-grants", 900, 8, 2.02, "db.r6i.2xlarge", 18, 0)]:
        tg = tag(key_, "prod", team_)
        v_ = vcpu0 * (1.0 if day.weekday() < 5 else 0.7) * noise()
        if key_ == "cms-ab2d" and day >= pd.Timestamp("2026-10-01"):
            v_ *= 0.80   # OPT-02 rightsized Fargate tasks
        svc_arn = f"arn:aws-us-gov:ecs:us-gov-west-1:{acct_}:service/{key_}-prod/api"
        aws(day, acct_, "AmazonECS", "Compute", "UGW1-Fargate-vCPU-Hours:perCPU", "FargateTask", svc_arn, v_, 0.04945, "hours", tg, "Fargate vCPU hour")
        aws(day, acct_, "AmazonECS", "Compute", "UGW1-Fargate-GB-Hours", "FargateTask", svc_arn, v_ * 4, 0.00543, "hours", tg, "Fargate GB hour")
        aws(day, acct_, "AmazonRDS", "Database Instance", f"UGW1-Multi-AZUsage:{rds_type}", "CreateDBInstance:0014",
            f"arn:aws-us-gov:rds:us-gov-west-1:{acct_}:db:{key_}-prod-pg", 24, rds_rate, "Hrs", tg, f"RDS PostgreSQL Multi-AZ {rds_type}", itype=rds_type)
        aws(day, acct_, "AmazonS3", "Storage", "UGW1-TimedStorage-ByteHrs", "PutObject", f"{key_}-data-prod", s3tb * 1000 * ramp(day, 0.92, 1.08) / dim(day),
            0.0262 if (key_ == "cms-ab2d" and day >= pd.Timestamp("2026-09-01")) else 0.039, "GB-Mo", tg,
            "S3 Intelligent-Tiering storage (blended)" if (key_ == "cms-ab2d" and day >= pd.Timestamp("2026-09-01")) else "S3 Standard storage")
        aws(day, acct_, "AmazonCloudWatch", "Data Payload", "UGW1-DataProcessing-Bytes", "PutLogEvents", "", logs0 * noise(0.1), 0.63, "GB", tg, "CloudWatch Logs ingestion")
        aws(day, acct_, "AWSELB", "Load Balancer-Application", "UGW1-LCUUsage", "LoadBalancing:Application",
            f"arn:aws-us-gov:elasticloadbalancing:us-gov-west-1:{acct_}:loadbalancer/app/{key_}-prod", 500 * noise(), 0.009, "LCU-Hrs", tg, "ALB LCU hour")
        if glue:
            aws(day, acct_, "AWSGlue", "AWS Glue", "UGW1-ETL-DPU-Hour", "Jobrun", f"arn:aws-us-gov:glue:us-gov-west-1:{acct_}:job/{key_}-etl",
                glue * (1.0 if day.weekday() < 5 else 0.4) * noise(0.15), 0.528, "DPU-Hour", tg, "AWS Glue ETL job DPU-Hour")
        aws(day, "210000000003", "AmazonECS", "Compute", "UGW1-Fargate-vCPU-Hours:perCPU", "FargateTask",
            f"arn:aws-us-gov:ecs:us-gov-west-1:210000000003:service/{key_}-stg/api", vcpu0 * 0.15 * noise(), 0.04945, "hours", tag(key_, "staging", team_), "Fargate vCPU hour")
    # ---------------- Shared nonprod sandbox (tags required) ----------------
    N = "210000000003"
    aws(day, N, "AmazonEKS", "Compute", "UGW1-AmazonEKS-Hours:perCluster", "CreateOperation",
        f"arn:aws-us-gov:eks:us-gov-west-1:{N}:cluster/va-claims-dev", 24, 0.10, "Hrs", tag("va-claims-ai", "dev", "ai-platform"), "Amazon EKS cluster usage")
    eks_nodes(day, N, "va-claims-dev", 2, "m6i.xlarge", 0.242, tag("va-claims-ai", "dev", "ai-platform"))
    eks_nodes(day, N, "va-claims-stg", 2, "m6i.2xlarge", 0.484, tag("va-claims-ai", "Staging", "ai-platform"))  # casing drift
    aws(day, N, "AmazonRDS", "Database Instance", "UGW1-InstanceUsage:db.t4g.medium", "CreateDBInstance:0021",
        f"arn:aws-us-gov:rds:us-gov-west-1:{N}:cluster:va-claims-dev", 24, 0.087, "Hrs", tag("va-claims-ai", "dev", "ai-platform"), "Aurora db.t4g.medium", itype="db.t4g.medium")
    for model, rin, rout, tin, tout in [("claude-haiku-4-5", 0.001, 0.005, 6000, 300), ("claude-sonnet-4-6", 0.003, 0.015, 12000, 1200)]:
        dev_calls = 1800 * (1.0 if day.weekday() < 5 else 0.1) * noise(0.2)
        aws(day, N, "AmazonBedrock", "Amazon Bedrock", f"UGW1-{model}-input-tokens", "InvokeModelInference", "", dev_calls * tin / 1000, rin, "1K tokens", {}, f"Bedrock {model} input tokens per 1K")
        aws(day, N, "AmazonBedrock", "Amazon Bedrock", f"UGW1-{model}-output-tokens", "InvokeModelInference", "", dev_calls * tout / 1000, rout, "1K tokens", {}, f"Bedrock {model} output tokens per 1K")
    # CMS nonprod with inconsistent tags (project alias + env spelling)
    aws(day, N, "AmazonECS", "Compute", "UGW1-Fargate-vCPU-Hours:perCPU", "FargateTask", f"arn:aws-us-gov:ecs:us-gov-west-1:{N}:service/bfd-stg/fhir-api",
        310 * noise(), 0.04945, "hours", {"user_Project": "CMS-BFD", "user_Environment": "stg", "user_team": "cms-delivery"}, "Fargate vCPU hour")
    aws(day, N, "AmazonECS", "Compute", "UGW1-Fargate-vCPU-Hours:perCPU", "FargateTask", f"arn:aws-us-gov:ecs:us-gov-west-1:{N}:service/bfd-dev/fhir-api",
        160 * noise() * (1 if day.weekday() < 5 else 0.3), 0.04945, "hours", tag("cms_bfd", "development", "cms-delivery"), "Fargate vCPU hour")
    aws(day, N, "AmazonRDS", "Database Instance", "UGW1-InstanceUsage:db.r6i.large", "CreateDBInstance:0014",
        f"arn:aws-us-gov:rds:us-gov-west-1:{N}:db:bfd-stg-pg", 24, 0.505, "Hrs", tag("cms-bfd", "stage", None), "RDS PostgreSQL db.r6i.large", itype="db.r6i.large")
    # Orphaned EBS volumes / snapshots with no tags at all -> truly unallocated
    aws(day, N, "AmazonEC2", "Storage", "UGW1-EBS:VolumeUsage.gp3", "CreateVolume-Gp3", f"arn:aws-us-gov:ec2:us-gov-west-1:{N}:volume/vol-0orphan",
        ramp(day, 2400, 3900) / dim(day), 0.096, "GB-Mo", {}, "EBS gp3 provisioned storage")
    aws(day, N, "AmazonEC2", "Storage", "UGW1-EBS:SnapshotUsage", "CreateSnapshot", f"arn:aws-us-gov:ec2:us-gov-west-1:{N}:snapshot/snap-0orphan",
        ramp(day, 9000, 14000) / dim(day), 0.055, "GB-Mo", {}, "EBS snapshot storage")
    # ANOMALY: GPU fine-tuning box left running from Nov 6 - only a Name tag
    if day >= pd.Timestamp("2026-11-06"):
        aws(day, N, "AmazonEC2", "Compute Instance", "UGW1-BoxUsage:g5.12xlarge", "RunInstances",
            f"arn:aws-us-gov:ec2:us-gov-west-1:{N}:instance/i-0gpu5f1n3tun3", 24, 6.81, "Hrs",
            {"user_name": "va-claims-finetune-test"}, "$6.81 per On Demand Linux g5.12xlarge Instance Hour", itype="g5.12xlarge")
    # ---------------- Shared services ---------------------------------------
    S = "210000000004"
    ts = tag("shared-platform", "shared", "platform-eng")
    aws(day, S, "AmazonVPC", "Network", "UGW1-TransitGateway-Hours", "TransitGatewayVPC", f"arn:aws-us-gov:ec2:us-gov-west-1:{S}:transit-gateway/tgw-0core",
        24 * 5, 0.06, "Hrs", ts, "Transit Gateway attachment hour")
    aws(day, S, "AmazonVPC", "Network", "UGW1-TransitGateway-Bytes", "TransitGatewayVPC", f"arn:aws-us-gov:ec2:us-gov-west-1:{S}:transit-gateway/tgw-0core",
        520 * noise(0.1), 0.02, "GB", ts, "Transit Gateway data processed")
    if day.weekday() < 5:
        eks_nodes(day, S, "gha-runners", 4, "c6i.2xlarge", 0.43, tag("shared-platform", "shared", "platform-eng", "ci-runner"))
    for prod, fam, ut, amt, rate, d in [("AmazonGuardDuty", "Security", "UGW1-PaidEventsAnalyzed", 1.0, 16.5, "GuardDuty events analyzed"),
                                        ("AWSConfig", "Management Tools - AWS Config Rules", "UGW1-ConfigRuleEvaluations", 9000, 0.001, "Config rule evaluations"),
                                        ("AWSSecurityHub", "Security", "UGW1-PaidComplianceCheck", 4800, 0.0012, "Security Hub checks"),
                                        ("AWSCloudTrail", "Management Tools - AWS CloudTrail Data Events", "UGW1-DataEventsRecorded", 2.9e6, 1e-6, "CloudTrail data events")]:
        aws(day, S, prod, fam, ut, "", "", amt * noise(0.08), rate, "Events", ts, d)
    # Savings Plan recurring fee (owned by shared-services)
    used = 6 * 24 * M6I4XL_SP
    aws(day, S, "ComputeSavingsPlans", "Savings Plan", "UGW1-ComputeSP:1yrNoUpfront", "", SP_ARN, 24, SP_COMMIT_HR, "Hrs", {},
        "1 year No Upfront Compute Savings Plan", line_type="SavingsPlanRecurringFee",
        savings_plan_savings_plan_a_r_n=SP_ARN, savings_plan_total_commitment_to_date=round(24 * SP_COMMIT_HR, 6),
        savings_plan_used_commitment=round(used, 6),
        savings_plan_recurring_commitment_for_billing_period=round(SP_COMMIT_HR * 24 * dim(day), 2))

aws_df = pd.DataFrame(aws_rows)

# Monthly items: Business Support fee (tiered on usage) and a Bedrock promotional credit
credit_pool = 15000.0
extra = []
for m in MONTHS:
    d0 = pd.Timestamp(m + "-01")
    mdf = aws_df[aws_df.line_item_usage_start_date.str.startswith(m)]
    usage = mdf.line_item_unblended_cost.sum()
    fee = 0.10 * min(usage, 10000) + 0.07 * max(0, min(usage, 80000) - 10000) + 0.05 * max(0, min(usage, 250000) - 80000) + 0.03 * max(0, usage - 250000)
    aws(d0, "210000000004", "AWSSupportBusiness", "Support", "UGW1-Dollar", "", "", 1, round(fee, 2), "Dollar", {},
        "AWS Support (Business) monthly fee", line_type="Fee")
    if m >= "2026-08" and credit_pool > 0:
        bed = mdf[(mdf.line_item_product_code == "AmazonBedrock") & (mdf.line_item_usage_account_id == "210000000001")].line_item_unblended_cost.sum()
        amt = min(credit_pool, bed * 0.6)
        credit_pool -= amt
        aws(d0, "210000000001", "AmazonBedrock", "Amazon Bedrock", "UGW1-Credit", "", "", 1, -round(amt, 2), "Dollar", {},
            "AWS Generative AI promotional credit (mock)", line_type="Credit")
aws_df = pd.DataFrame(aws_rows)
(RAW / "aws_cur2").mkdir(parents=True, exist_ok=True)
for m in MONTHS:
    aws_df[aws_df.bill_billing_period_start_date.str.startswith(m)].to_csv(RAW / "aws_cur2" / f"cur2_{m}.csv", index=False)

# ---------------------------------------------------------------------------
# Azure Government - Cost Management export, EA schema v2024-08-01 (actual cost)
# ---------------------------------------------------------------------------
AZ_COLS = ["InvoiceSectionName", "AccountName", "AccountOwnerId", "SubscriptionId", "SubscriptionName", "ResourceGroup",
           "ResourceLocation", "Date", "ProductName", "MeterCategory", "MeterSubCategory", "MeterId", "MeterName", "MeterRegion",
           "UnitOfMeasure", "Quantity", "EffectivePrice", "CostInBillingCurrency", "CostCenter", "ConsumedService", "ResourceId",
           "Tags", "OfferId", "AdditionalInfo", "ServiceInfo1", "ServiceInfo2", "ResourceName", "ReservationId", "ReservationName",
           "UnitPrice", "ProductOrderId", "ProductOrderName", "Term", "PublisherType", "PublisherName", "ChargeType", "Frequency",
           "PricingModel", "AvailabilityZone", "BillingAccountId", "BillingAccountName", "BillingCurrencyCode",
           "BillingPeriodStartDate", "BillingPeriodEndDate", "BillingProfileId", "BillingProfileName", "InvoiceSectionId",
           "IsAzureCreditEligible", "PartNumber", "PayGPrice", "PlanName", "ServiceFamily", "CostAllocationRuleName",
           "benefitId", "benefitName", "AccountId", "ResourceLocationNormalized"]
SUBS = {r.account_name: r.account_id for r in account_map[account_map.provider == "Azure"].itertuples()}
RES_ID = "/subscriptions/{sub}/resourceGroups/{rg}/providers/{prov}/{name}"
RI_ID, RI_NAME, RI_COST = "a1b2c3d4-0000-4000-8000-0000000r1sql", "ma-prod-sqlbc-8vcore-1yr", 14400.0
az_rows = []

def az_tags(d):
    # Azure exports emit tags as JSON key/value pairs WITHOUT surrounding braces
    return ",".join(f'"{k}": "{v}"' for k, v in d.items())

def az(day, sub, rg, loc, prod, cat, subcat, meter, uom, qty, price, prov, name, tags, svc_family,
       charge="Usage", freq="UsageBased", pricing="On Demand", reservation=None, cost=None):
    bp = day.replace(day=1)
    cost = round(qty * price, 6) if cost is None else cost
    rid = RES_ID.format(sub=SUBS[sub], rg=rg, prov=prov, name=name) if name else ""
    az_rows.append({
        "InvoiceSectionName": "Nava Federal & State Delivery", "AccountName": "nava-azure-gov-ea", "AccountOwnerId": "cloud-billing@example.com",
        "SubscriptionId": SUBS[sub], "SubscriptionName": sub, "ResourceGroup": rg, "ResourceLocation": loc,
        "Date": day.strftime("%m/%d/%Y"), "ProductName": prod, "MeterCategory": cat, "MeterSubCategory": subcat,
        "MeterId": str(uuid.uuid5(uuid.NAMESPACE_DNS, prod + meter)), "MeterName": meter, "MeterRegion": loc.replace("usgov", "USGov "),
        "UnitOfMeasure": uom, "Quantity": round(qty, 6), "EffectivePrice": 0 if pricing == "Reservation" and charge == "Usage" else price,
        "CostInBillingCurrency": cost, "CostCenter": "", "ConsumedService": prov.split("/")[0], "ResourceId": rid,
        "Tags": az_tags(tags), "OfferId": "MS-AZR-USGOV-0017P", "AdditionalInfo": "", "ServiceInfo1": "", "ServiceInfo2": "",
        "ResourceName": name.split("/")[-1] if name else "", "ReservationId": reservation or "", "ReservationName": RI_NAME if reservation else "",
        "UnitPrice": price, "ProductOrderId": RI_ID if reservation else "", "ProductOrderName": RI_NAME if reservation else "",
        "Term": "12" if charge == "Purchase" else "", "PublisherType": "Azure", "PublisherName": "Microsoft", "ChargeType": charge,
        "Frequency": freq, "PricingModel": pricing, "AvailabilityZone": "", "BillingAccountId": "87654321",
        "BillingAccountName": "Nava PBC - Azure Government (mock)", "BillingCurrencyCode": "USD",
        "BillingPeriodStartDate": bp.strftime("%m/%d/%Y"), "BillingPeriodEndDate": (bp + pd.offsets.MonthEnd(0)).strftime("%m/%d/%Y"),
        "BillingProfileId": "87654321", "BillingProfileName": "Nava PBC EA", "InvoiceSectionId": "1234567",
        "IsAzureCreditEligible": "True", "PartNumber": "", "PayGPrice": price, "PlanName": "", "ServiceFamily": svc_family,
        "CostAllocationRuleName": "", "benefitId": "", "benefitName": "", "AccountId": "7654321", "ResourceLocationNormalized": loc,
    })

for day in DAYS:
    il_vol = il_claims[day.strftime("%Y-%m")] * daily_share(day)
    # ------------- Illinois UI portal - prod (usgovvirginia) ---------------
    t = {"project": "il-ui-portal", "environment": "prod", "team": "states-delivery", "cost-center": "IL-IDES-2026"}
    for i in range(6):
        az(day, "IL-UI-Prod", "rg-il-ui-aks-nodes", "usgovvirginia", "Virtual Machines Dsv5 Series - D8s v5 - US Gov Virginia",
           "Virtual Machines", "Dsv5 Series", "D8s v5", "1 Hour", 24, 0.4608, "Microsoft.Compute/virtualMachineScaleSets",
           f"aks-il-ui-prod-vmss/{i}", t, "Compute")
    az(day, "IL-UI-Prod", "rg-il-ui-data", "usgovvirginia", "SQL Database Single General Purpose - Compute Gen5 - US Gov Virginia",
       "SQL Database", "Single General Purpose - Compute Gen5", "vCore", "1 Hour", 16 * 24, 0.3034, "Microsoft.Sql/servers", "sql-il-ui-prod/databases/claimant", t, "Databases")
    az(day, "IL-UI-Prod", "rg-il-ui-edge", "usgovvirginia", "Application Gateway WAF v2 - US Gov Virginia", "Application Gateway", "WAF v2",
       "Fixed Cost", "1 Hour", 24, 0.5316, "Microsoft.Network/applicationGateways", "agw-il-ui-prod", t, "Networking")
    az(day, "IL-UI-Prod", "rg-il-ui-data", "usgovvirginia", "General Block Blob v2 - Hot LRS - US Gov Virginia", "Storage", "General Block Blob v2",
       "Hot LRS Data Stored", "1 GB/Month", ramp(day, 7800, 9600) / dim(day), 0.0255, "Microsoft.Storage/storageAccounts", "stilclaimantdocs", t, "Storage")
    az(day, "IL-UI-Prod", "rg-il-ui-ops", "usgovvirginia", "Log Analytics - US Gov Virginia", "Log Analytics", "", "Pay-as-you-go Data Ingestion",
       "1 GB", 26 * noise(0.1), 3.45, "Microsoft.OperationalInsights/workspaces", "law-il-ui-prod", t, "Management and Governance")
    if day >= pd.Timestamp("2026-08-01"):  # claimant assistant pilot on Azure OpenAI
        conv = il_vol * ramp(day, 0.05, 0.35, "2026-08-01")
        az(day, "IL-UI-Prod", "rg-il-ui-ai", "usgovvirginia", "Azure OpenAI - gpt-4o - Input Tokens", "Foundry Models", "Azure OpenAI",
           "gpt-4o-0806-Inp-glbl Tokens", "1K", conv * 4.5, 0.0025, "Microsoft.CognitiveServices/accounts", "aoai-il-ui-assist", t, "AI + Machine Learning")
        az(day, "IL-UI-Prod", "rg-il-ui-ai", "usgovvirginia", "Azure OpenAI - gpt-4o - Output Tokens", "Foundry Models", "Azure OpenAI",
           "gpt-4o-0806-Outp-glbl Tokens", "1K", conv * 0.6, 0.01, "Microsoft.CognitiveServices/accounts", "aoai-il-ui-assist", t, "AI + Machine Learning")
    # ------------- Illinois nonprod -----------------------------------------
    for env, n in [("staging", 3), ("dev", 2)]:
        tn = {"project": "il-ui-portal", "environment": env, "team": "states-delivery"}
        for i in range(n):
            az(day, "IL-UI-NonProd", f"rg-il-ui-{env}", "usgovvirginia", "Virtual Machines Dsv5 Series - D4s v5 - US Gov Virginia",
               "Virtual Machines", "Dsv5 Series", "D4s v5", "1 Hour",
               (24 if day < pd.Timestamp("2026-09-15") else (12 if day.weekday() < 5 else 0.0001)), 0.2304, "Microsoft.Compute/virtualMachineScaleSets", f"aks-il-ui-{env}-vmss/{i}", tn, "Compute")
        az(day, "IL-UI-NonProd", f"rg-il-ui-{env}", "usgovvirginia", "SQL Database Single General Purpose - Compute Gen5 - US Gov Virginia",
           "SQL Database", "Single General Purpose - Compute Gen5", "vCore", "1 Hour", 4 * 24, 0.3034, "Microsoft.Sql/servers", f"sql-il-ui-{env}/databases/claimant", tn, "Databases")
    # ANOMALY: verbose debug logging left on in IL dev from Nov 18
    la = 5 * noise(0.1) * (7.5 if day >= pd.Timestamp("2026-11-18") else 1)
    az(day, "IL-UI-NonProd", "rg-il-ui-dev", "usgovvirginia", "Log Analytics - US Gov Virginia", "Log Analytics", "", "Pay-as-you-go Data Ingestion",
       "1 GB", la, 3.45, "Microsoft.OperationalInsights/workspaces", "law-il-ui-dev", {"project": "il-ui-portal", "environment": "dev", "team": "states-delivery"}, "Management and Governance")
    # ------------- Maryland benefits - prod (usgovarizona) -----------------
    tm = {"project": "ma-pfml", "environment": "production", "team": "states-delivery"}
    for i in range(4):
        az(day, "MA-PFML-Prod", "rg-ma-web", "usgovarizona", "Azure App Service Premium v3 Plan - P2 v3 - US Gov Arizona", "Azure App Service",
           "Premium v3 Plan", "P2 v3 App", "1 Hour", 24, 0.52, "Microsoft.Web/serverfarms", f"asp-ma-pfml-prod-{i}", tm, "Compute")
    covered = day >= pd.Timestamp("2026-08-01")
    az(day, "MA-PFML-Prod", "rg-ma-data", "usgovarizona", "SQL Database Single Business Critical - Compute Gen5 - US Gov Arizona", "SQL Database",
       "Single Business Critical - Compute Gen5", "vCore", "1 Hour", 8 * 24, 0.8195, "Microsoft.Sql/servers", "sql-ma-prod/databases/eligibility", tm, "Databases",
       pricing="Reservation" if covered else "On Demand", reservation=RI_ID if covered else None, cost=0.0 if covered else None)
    az(day, "MA-PFML-Prod", "rg-ma-data", "usgovarizona", "General Block Blob v2 - Hot LRS - US Gov Arizona", "Storage", "General Block Blob v2",
       "Hot LRS Data Stored", "1 GB/Month", ramp(day, 3100, 3900) / dim(day), 0.0255, "Microsoft.Storage/storageAccounts", "stmapfmldocs", tm, "Storage")
    az(day, "MA-PFML-Prod", "rg-ma-ops", "usgovarizona", "Log Analytics - US Gov Arizona", "Log Analytics", "", "Pay-as-you-go Data Ingestion",
       "1 GB", 11 * noise(0.1), 3.45, "Microsoft.OperationalInsights/workspaces", "law-ma-prod", tm, "Management and Governance")
    # ------------- Maryland nonprod: messy tags + untagged storage ----------
    tmn = {"Project": "MA PFML", "Environment": "Dev"}
    for i in range(2):
        az(day, "MA-PFML-NonProd", "rg-ma-dev", "usgovarizona", "Azure App Service Premium v3 Plan - P1 v3 - US Gov Arizona", "Azure App Service",
           "Premium v3 Plan", "P1 v3 App", "1 Hour", 24, 0.26, "Microsoft.Web/serverfarms", f"asp-ma-pfml-dev-{i}", tmn, "Compute")
    az(day, "MA-PFML-NonProd", "rg-ma-dev", "usgovarizona", "SQL Database Single General Purpose - Compute Gen5 - US Gov Arizona", "SQL Database",
       "Single General Purpose - Compute Gen5", "vCore", "1 Hour", 4 * 24, 0.3034, "Microsoft.Sql/servers", "sql-ma-dev/databases/eligibility", tmn, "Databases")
    az(day, "MA-PFML-NonProd", "rg-ma-diag", "usgovarizona", "Standard Page Blob - US Gov Arizona", "Storage", "Standard Page Blob",
       "LRS Data Stored", "1 GB/Month", 4200 / dim(day), 0.0528, "Microsoft.Storage/storageAccounts", "stmadiag8812", {}, "Storage")

# Reservation purchase (actual cost shows the full upfront) + an SLA refund
az(pd.Timestamp("2026-08-01"), "MA-PFML-Prod", "", "usgovarizona", "SQL Database Reserved Capacity - Business Critical Gen5", "SQL Database",
   "Reservation", "vCore - 1 Year", "1", 1, RI_COST, "Microsoft.Capacity/reservationOrders", "", {}, "Databases",
   charge="Purchase", freq="OneTime", pricing="Reservation", reservation=RI_ID, cost=RI_COST)
az(pd.Timestamp("2026-09-12"), "MA-PFML-Prod", "rg-ma-web", "usgovarizona", "Azure App Service Premium v3 Plan - P2 v3 - US Gov Arizona", "Azure App Service",
   "Premium v3 Plan", "SLA Credit", "1", 1, -350.0, "Microsoft.Web/serverfarms", "asp-ma-pfml-prod-0", tm, "Compute", charge="Refund", freq="OneTime", cost=-350.0)

az_df = pd.DataFrame(az_rows)[AZ_COLS]
(RAW / "azure_cost_export").mkdir(parents=True, exist_ok=True)
az_df["_m"] = pd.to_datetime(az_df.Date, format="%m/%d/%Y").dt.strftime("%Y-%m")
for m in MONTHS:
    az_df[az_df._m == m].drop(columns="_m").to_csv(RAW / "azure_cost_export" / f"actual_{m}.csv", index=False)

# ---------------------------------------------------------------------------
# GCP - standard usage cost export (BigQuery), flattened to CSV
# ---------------------------------------------------------------------------
gcp_rows = []
promo_left = 3000.0
def gcp(day, proj, svc_id, svc, sku_id, sku, amt, unit, price, labels, credits=None, region="us-east4"):
    cost = round(amt * price, 6)
    gcp_rows.append({
        "billing_account_id": "01A2B3-C4D5E6-F7G8H9", "service.id": svc_id, "service.description": svc,
        "sku.id": sku_id, "sku.description": sku,
        "usage_start_time": day.strftime("%Y-%m-%d 00:00:00 UTC"), "usage_end_time": (day + pd.Timedelta(days=1)).strftime("%Y-%m-%d 00:00:00 UTC"),
        "project.id": proj, "project.name": proj, "project.number": str(zlib.crc32(proj.encode())),
        "labels": json.dumps([{"key": k, "value": v} for k, v in labels.items()]), "system_labels": "[]",
        "location.location": region, "location.region": region, "export_time": (day + pd.Timedelta(hours=30)).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "cost": cost, "currency": "USD", "currency_conversion_rate": 1.0, "usage.amount": round(amt, 6), "usage.unit": unit,
        "usage.amount_in_pricing_units": round(amt, 6), "usage.pricing_unit": unit,
        "credits": json.dumps(credits or []), "invoice.month": day.strftime("%Y%m"), "cost_type": "regular", "adjustment_info": "",
    })
for day in DAYS:
    wk = 1.0 if day.weekday() < 5 else 0.2
    lab = {"team": "nava-labs", "env": "dev", "project": "nava-labs"}
    gin, gout = 38 * wk * noise(0.25) * ramp(day, 0.7, 1.6), 4.2 * wk * noise(0.25) * ramp(day, 0.7, 1.6)  # millions of tokens
    for sku, amt, price in [("Gemini 2.5 Pro Input Text Tokens", gin, 1.25), ("Gemini 2.5 Pro Output Text Tokens", gout, 10.0)]:
        cost = amt * price
        cr = []
        if promo_left > 0:
            use = min(promo_left, cost)
            promo_left -= use
            cr = [{"name": "GenAI App Builder trial credit", "amount": -round(use, 6), "full_name": "GenAI App Builder trial credit",
                   "id": "promo-genai-mock", "type": "PROMOTION"}]
        gcp(day, "nava-labs-genai", "C7E2-9256-1C43", "Vertex AI", "GEM-25P-IN" if "Input" in sku else "GEM-25P-OUT", sku, amt, "1M tokens", price, lab, cr, "us-central1")
    gcp(day, "nava-labs-sandbox", "24E6-581D-38E5", "BigQuery", "BQ-ANALYSIS", "Analysis (US)", 1.6 * wk * noise(0.3), "tebibyte", 6.25, lab)
    gcp(day, "nava-labs-genai", "152E-C115-5142", "Cloud Run", "CR-CPU", "CPU Allocation Time (tier 1)", 210000 * wk * noise(0.2), "vCPU-seconds", 0.000024, lab)
    ce = 2 * 24
    gcp(day, "nava-labs-sandbox", "6F81-5844-456A", "Compute Engine", "N2-CORE", "N2 Instance Core running in Virginia", ce * 8, "hour", 0.031611,
        {"team": "nava-labs", "env": "dev"}, [{"name": "Sustained Usage Discount", "amount": -round(ce * 8 * 0.031611 * 0.2, 6),
                                               "full_name": "Sustained Usage Discount", "id": "sud", "type": "SUSTAINED_USAGE_DISCOUNT"}])
    gcp(day, "nava-labs-sandbox", "95FF-2EF5-5EA1", "Cloud Storage", "GCS-STD", "Standard Storage US Multi-region", 2600 / dim(day), "gibibyte month", 0.026, {})
gcp_df = pd.DataFrame(gcp_rows)
(RAW / "gcp_billing_export").mkdir(parents=True, exist_ok=True)
for m in MONTHS:
    gcp_df[gcp_df["invoice.month"] == m.replace("-", "")].to_csv(RAW / "gcp_billing_export" / f"gcp_billing_{m}.csv", index=False)

# ---------------------------------------------------------------------------
# SaaS invoices
# ---------------------------------------------------------------------------
saas = []
def inv(vendor, m, sku, desc, qty, unit, price, inv_id):
    s = pd.Timestamp(m + "-01")
    saas.append({"vendor": vendor, "invoice_id": inv_id, "invoice_date": (s + pd.offsets.MonthBegin(1)).strftime("%Y-%m-%d"),
                 "billing_period_start": s.strftime("%Y-%m-%d"), "billing_period_end": (s + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d"),
                 "sku": sku, "description": desc, "quantity": round(qty, 3), "unit": unit, "unit_price": price,
                 "amount": round(qty * price, 2), "currency": "USD"})
eng_seats = int(teams.engineering_seats.sum())
dd_rows = []
for k, m in enumerate(MONTHS):
    seats = eng_seats + k * 2 - (18 if m >= "2026-10" else 0)   # OPT-05 reclaimed inactive seats
    inv("GitHub", m, "GHEC", "GitHub Enterprise Cloud - user/month", seats, "user", 21.0, f"GH-{m}-88123")
    inv("GitHub", m, "COPILOT-BIZ", "GitHub Copilot Business - user/month", int(seats * 0.82), "user", 19.0, f"GH-{m}-88123")
    inv("GitHub", m, "ACTIONS-LINUX", "Actions minutes (Linux) beyond included", 41000 + 4000 * k, "minute", 0.008, f"GH-{m}-88123")
    inv("Atlassian", m, "JIRA-PREM", "Jira Premium - user/month", int(teams.headcount.sum()) + 6, "user", 13.53, f"AT-{m}-5521")
    inv("Atlassian", m, "CONF-PREM", "Confluence Premium - user/month", int(teams.headcount.sum()) + 6, "user", 10.44, f"AT-{m}-5521")
    inv("PagerDuty", m, "PD-BUS", "PagerDuty Business - user/month", int(teams.oncall_users.sum()), "user", 41.0, f"PD-{m}-0091")
    # Datadog: usage attribution by project tag drives both invoice and allocation
    hosts = {"va-claims-ai": 6 + (2 if m >= "2026-09" else 0), "cms-bfd": 22 + (10 if m >= "2026-10" else 0), "cms-ab2d": 20, "cms-dmod": 16, "hhs-grants": 10,
             "il-ui-portal": 11, "ma-pfml": 7, "shared-platform": 9, "untagged": 4}
    logs = {"va-claims-ai": 800, "cms-ab2d": 2100, "cms-dmod": 1500, "hhs-grants": 700, "cms-bfd": 2600 * (1.6 if m >= "2026-10" else 1), "il-ui-portal": 900 * (2.5 if m == "2026-11" else 1),
            "ma-pfml": 420, "shared-platform": 800, "untagged": 150}
    apm = {"va-claims-ai": 4, "cms-ab2d": 10, "cms-dmod": 8, "hhs-grants": 6, "cms-bfd": 14 + (6 if m >= "2026-10" else 0), "il-ui-portal": 6, "ma-pfml": 4, "shared-platform": 0, "untagged": 0}
    for p in hosts:
        dd_rows.append({"month": m, "tag_key": "project", "tag_value": p, "infra_hosts": hosts[p], "apm_hosts": apm[p], "logs_ingested_gb": round(logs[p], 1)})
    inv("Datadog", m, "INFRA-PRO", "Infrastructure Pro - host/month (annual)", sum(hosts.values()), "host", 15.0, f"DD-{m}-4410")
    inv("Datadog", m, "APM", "APM - host/month (annual)", sum(apm.values()), "host", 31.0, f"DD-{m}-4410")
    inv("Datadog", m, "LOGS-INGEST", "Log Management - ingested GB", sum(logs.values()), "GB", 0.10, f"DD-{m}-4410")
    inv("Datadog", m, "LOGS-15D", "Log Management - indexed events (15-day retention), per 1M", sum(logs.values()) * 0.12, "1M events", 1.70, f"DD-{m}-4410")
saas_df = pd.DataFrame(saas)
(RAW / "saas_invoices").mkdir(parents=True, exist_ok=True)
for v, g in saas_df.groupby("vendor"):
    g.to_csv(RAW / "saas_invoices" / f"{v.lower()}_invoices.csv", index=False)
pd.DataFrame(dd_rows).to_csv(RAW / "saas_invoices" / "datadog_usage_attribution.csv", index=False)

# ---------------------------------------------------------------------------
# AI token usage exports (Anthropic Console, OpenAI org costs)
# ---------------------------------------------------------------------------
ANTH = {  # $/MTok: input, output, cache write (1.25x input), cache read
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}
an_rows, oa_rows = [], []
for day in DAYS:
    wk = 1.0 if day.weekday() < 5 else 0.15
    plan = [
        ("wrkspc_engprod", "eng-productivity", "claude-code-team", "claude-sonnet-5-5", 290e6 * ramp(day, 0.6, 1.5), 1.6e6, 0.82),
        ("wrkspc_engprod", "eng-productivity", "claude-code-team", "claude-opus-5-5", 66e6 * ramp(day, 0.4, 1.8), 0.5e6, 0.80),
        ("wrkspc_navalabs", "nava-labs-rnd", "labs-agents", "claude-opus-5-5", 14e6, 0.6e6, 0.55),
        ("wrkspc_navalabs", "nava-labs-rnd", "labs-agents", "claude-haiku-5-5", 60e6, 3e6, 0.30),
        ("wrkspc_vaeval", "va-claims-ai-eval", "eval-harness", "claude-sonnet-5-5", 18e6 * (2.4 if day.day in (3, 4, 17, 18) else 1), 1.1e6, 0.65),
    ]
    for wid, wname, key, model, tin, tout, cache_hit in plan:
        tin, tout = tin * wk * noise(0.15), tout * wk * noise(0.15)
        cr, cw = tin * cache_hit, tin * 0.06
        un = tin - cr - cw
        pin, pout, pcw, pcr = ANTH[model]
        cost = (un * pin + tout * pout + cw * pcw + cr * pcr) / 1e6
        an_rows.append({"date": day.strftime("%Y-%m-%d"), "workspace_id": wid, "workspace_name": wname, "api_key_name": key, "model": model,
                        "service_tier": "standard", "context_window": "0-200k", "uncached_input_tokens": int(un),
                        "cache_creation_input_tokens": int(cw), "cache_read_input_tokens": int(cr), "output_tokens": int(tout),
                        "web_search_requests": int(rng.integers(0, 40) * wk) if wid == "wrkspc_navalabs" else 0, "cost_usd": round(cost, 4)})
    for pid, pname, model, tin, tout, pin, pout in [("proj_labs_eval", "labs-model-eval", "gpt-4.1", 6e6, 0.5e6, 2.0, 8.0),
                                                    ("proj_ma_search", "ma-pfml-policy-search-poc", "text-embedding-3-large", 9e6 if day < pd.Timestamp("2026-09-01") else 1.5e6, 0, 0.13, 0),
                                                    ("proj_ma_search", "ma-pfml-policy-search-poc", "gpt-4.1-mini", 4e6, 0.4e6, 0.40, 1.60)]:
        tin, tout = tin * wk * noise(0.2), tout * wk * noise(0.2)
        oa_rows.append({"start_time": day.strftime("%Y-%m-%dT00:00:00Z"), "end_time": (day + pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z"),
                        "organization_id": "org-navamock", "project_id": pid, "project_name": pname, "line_item": f"{model}, input+output",
                        "model": model, "input_tokens": int(tin), "output_tokens": int(tout), "num_model_requests": int(tin / 3000),
                        "amount_value": round((tin * pin + tout * pout) / 1e6, 4), "amount_currency": "usd"})
(RAW / "ai_usage").mkdir(parents=True, exist_ok=True)
pd.DataFrame(an_rows).to_csv(RAW / "ai_usage" / "anthropic_usage_cost.csv", index=False)
pd.DataFrame(oa_rows).to_csv(RAW / "ai_usage" / "openai_costs.csv", index=False)

# ---------------------------------------------------------------------------
REF.mkdir(parents=True, exist_ok=True)
projects.to_csv(REF / "projects.csv", index=False)
teams.to_csv(REF / "teams.csv", index=False)
account_map.to_csv(REF / "account_map.csv", index=False)
bm = []
for m in MONTHS:
    bm += [{"month": m, "project": "va-claims-ai", "metric": "claims_classified", "value": claims_month[m]},
           {"month": m, "project": "cms-bfd", "metric": "api_calls_millions", "value": bfd_calls[m]},
           {"month": m, "project": "cms-ab2d", "metric": "claims_records_millions", "value": ab2d_claims[m]},
           {"month": m, "project": "il-ui-portal", "metric": "ui_claims_filed", "value": il_claims[m]},
           {"month": m, "project": "ma-pfml", "metric": "pfml_applications", "value": md_apps[m]}]
pd.DataFrame(bm).to_csv(REF / "business_metrics.csv", index=False)
# Monthly budgets (contract ODC CLIN plans + internal budgets). CMS plan carries a planned
# Medicare Open Enrollment uplift for Oct-Dec.
BUD = {"va-claims-ai": 13000, "cms-bfd": 23000, "cms-ab2d": 25500, "cms-dmod": 16500, "hhs-grants": 9500, "il-ui-portal": 19500,
       "ma-pfml": 12500, "nava-labs": 6000, "shared-platform": 2800, "corporate": 2800}
bud = []
for m in MONTHS:
    for p_, b in BUD.items():
        bud.append({"month": m, "project": p_, "budget_usd": 27500 if (p_ == "cms-bfd" and m >= "2026-10") else b})
pd.DataFrame(bud).to_csv(REF / "budgets.csv", index=False)
# Tag normalization dictionary (the "tagging policy" in code form)
pd.DataFrame([
    ["project", "cms_bfd", "cms-bfd"], ["project", "CMS-BFD", "cms-bfd"], ["project", "MA PFML", "ma-pfml"],
    ["env", "Staging", "staging"], ["env", "stage", "staging"], ["env", "stg", "staging"], ["env", "development", "dev"],
    ["env", "Dev", "dev"], ["env", "production", "prod"], ["env", "Prod", "prod"],
], columns=["dimension", "raw_value", "canonical_value"]).to_csv(REF / "tag_normalization.csv", index=False)
pd.DataFrame([["name_prefix", "va-claims-", "va-claims-ai", "dev", "ai-platform"],
              ["name_prefix", "bfd-", "cms-bfd", "", "cms-delivery"]],
             columns=["rule", "pattern", "project", "env", "team"]).to_csv(REF / "name_pattern_rules.csv", index=False)

print(f"AWS rows {len(aws_df):,} | Azure rows {len(az_df):,} | GCP rows {len(gcp_df):,} | SaaS lines {len(saas_df):,} | "
      f"Anthropic rows {len(an_rows):,} | OpenAI rows {len(oa_rows):,}")
