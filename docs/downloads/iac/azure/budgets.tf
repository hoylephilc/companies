# Azure Government budgets per state subscription (SYNTHETIC subscription ids from
# reference/account_map.csv). Cost Management budgets evaluate ~daily; alerts go to an
# action group that emails FinOps and posts to the alert webhook.

terraform {
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "~> 4.10" }
  }
}

provider "azurerm" {
  features {}
  environment = "usgovernment"
}

variable "finops_email" { default = "finops-alerts@example.com" }

locals {
  # Monthly budget per subscription. Project budgets from reference/budgets.csv split prod/non-prod 70/30.
  subscriptions = {
    "IL-UI-Prod"      = { id = "6f1c2a10-0000-4000-8000-00000000a001", amount = 13650, owner = "il-ui-lead@example.com" }
    "IL-UI-NonProd"   = { id = "6f1c2a10-0000-4000-8000-00000000a002", amount = 5850, owner = "il-ui-lead@example.com" }
    "MA-PFML-Prod"    = { id = "6f1c2a10-0000-4000-8000-00000000b001", amount = 8750, owner = "ma-pfml-lead@example.com" }
    "MA-PFML-NonProd" = { id = "6f1c2a10-0000-4000-8000-00000000b002", amount = 3750, owner = "ma-pfml-lead@example.com" }
  }
}

resource "azurerm_resource_group" "finops" {
  name     = "rg-finops-governance"
  location = "usgovvirginia"
}

resource "azurerm_monitor_action_group" "finops" {
  name                = "ag-finops-alerts"
  resource_group_name = azurerm_resource_group.finops.name
  short_name          = "finops"
  email_receiver {
    name          = "finops"
    email_address = var.finops_email
  }
  webhook_receiver {
    name        = "ticketing"
    service_uri = "https://alerts.example.com/finops" # placeholder
  }
}

resource "azurerm_consumption_budget_subscription" "sub" {
  for_each        = local.subscriptions
  name            = "budget-${lower(each.key)}"
  subscription_id = "/subscriptions/${each.value.id}"
  amount          = each.value.amount
  time_grain      = "Monthly"

  time_period {
    start_date = "2026-12-01T00:00:00Z"
  }

  dynamic "notification" {
    for_each = { "50" = "Actual", "80" = "Actual", "100" = "Actual", "120" = "Actual" }
    content {
      enabled        = true
      threshold      = tonumber(notification.key)
      operator       = "GreaterThan"
      threshold_type = notification.value
      contact_emails = tonumber(notification.key) >= 80 ? [each.value.owner, var.finops_email] : [each.value.owner]
      contact_groups = tonumber(notification.key) >= 80 ? [azurerm_monitor_action_group.finops.id] : []
    }
  }

  notification {
    enabled        = true
    threshold      = 100
    operator       = "GreaterThan"
    threshold_type = "Forecasted"
    contact_emails = [each.value.owner, var.finops_email]
    contact_groups = [azurerm_monitor_action_group.finops.id]
  }
}

# Cost anomaly alerts are configured per subscription as a scheduled action of kind
# InsightAlert (Cost Management > Cost alerts > Anomaly alert). The azapi provider can manage it:
#   type = "Microsoft.CostManagement/scheduledActions@2023-11-01", kind = "InsightAlert",
#   properties.viewId = ".../providers/Microsoft.CostManagement/views/ms:DailyAnomalyByResourceGroup"
# Confirm availability in Azure Government before relying on it; the FOCUS-based detector in
# scripts/05 covers the gap.
