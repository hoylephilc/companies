# FinOps guardrails for the AWS Organization (SYNTHETIC account ids; real program names).
# GovCloud (US) accounts are billed through their associated standard (commercial) account,
# so Budgets, Cost Explorer and Cost Anomaly Detection are deployed against the commercial
# payer that owns the GovCloud billing relationship. Confirm feature availability per partition.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.80" }
  }
}

provider "aws" {
  region = "us-east-1" # Budgets / Cost Explorer APIs are global and served from us-east-1
}

variable "finops_email" {
  type    = string
  default = "finops-alerts@example.com" # placeholder distribution list
}

# Monthly budgets per project, from reference/budgets.csv (Nov 2026). Cost-allocation tag
# `project` must be activated in Billing before tag filters return data.
variable "project_budgets" {
  type = map(object({
    monthly_usd = number
    owner_email = string
    pricing     = string # T&M, FFP, state, internal
  }))
  default = {
    "va-claims-ai"    = { monthly_usd = 13000, owner_email = "va-claims-lead@example.com", pricing = "jv" }
    "cms-bfd"         = { monthly_usd = 27500, owner_email = "bfd-lead@example.com", pricing = "T&M" }
    "cms-ab2d"        = { monthly_usd = 25500, owner_email = "ab2d-lead@example.com", pricing = "T&M" }
    "cms-dmod"        = { monthly_usd = 16500, owner_email = "dmod-lead@example.com", pricing = "FFP" }
    "hhs-grants"      = { monthly_usd = 9500, owner_email = "grants-lead@example.com", pricing = "FFP" }
    "shared-platform" = { monthly_usd = 2800, owner_email = "platform-lead@example.com", pricing = "internal" }
  }
}

variable "nonprod_ou_id" {
  type    = string
  default = "ou-abcd-nonprod01" # placeholder
}
