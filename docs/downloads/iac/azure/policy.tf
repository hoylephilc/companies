# Azure Policy guardrails, assigned at the management group that holds the state subscriptions.

variable "mg_id" { default = "/providers/Microsoft.Management/managementGroups/mg-state-delivery" }

# Built-in: Require a tag on resource groups (Project, Env, Team)
resource "azurerm_management_group_policy_assignment" "require_rg_tags" {
  for_each             = toset(["Project", "Env", "Team"])
  name                 = "req-rg-tag-${lower(each.key)}"
  management_group_id  = var.mg_id
  policy_definition_id = "/providers/Microsoft.Authorization/policyDefinitions/96670d01-0a4d-4649-9c89-2d3abc0a5025"
  parameters           = jsonencode({ tagName = { value = each.key } })
}

# Built-in: Inherit a tag from the resource group if missing (modify effect, needs identity)
resource "azurerm_management_group_policy_assignment" "inherit_tags" {
  for_each             = toset(["Project", "Env", "Team"])
  name                 = "inherit-tag-${lower(each.key)}"
  management_group_id  = var.mg_id
  location             = "usgovvirginia"
  policy_definition_id = "/providers/Microsoft.Authorization/policyDefinitions/ea3f2387-9b95-492a-a190-fcdc54f7b070"
  parameters           = jsonencode({ tagName = { value = each.key } })
  identity { type = "SystemAssigned" }
}

# Custom: Log Analytics workspaces in non-prod must have a daily ingestion cap (IL debug-logging incident)
resource "azurerm_policy_definition" "la_daily_cap" {
  name                = "finops-la-daily-cap-nonprod"
  policy_type         = "Custom"
  mode                = "Indexed"
  display_name        = "Non-prod Log Analytics workspaces must set a daily cap"
  management_group_id = var.mg_id
  policy_rule         = file("${path.module}/policy_la_daily_cap.json")
}

resource "azurerm_management_group_policy_assignment" "la_daily_cap" {
  name                 = "la-daily-cap-nonprod"
  management_group_id  = var.mg_id
  policy_definition_id = azurerm_policy_definition.la_daily_cap.id
}

# Built-in: Allowed virtual machine size SKUs (blocks GPU sizes outside approved subscriptions)
resource "azurerm_management_group_policy_assignment" "allowed_vm_skus" {
  name                 = "allowed-vm-skus"
  management_group_id  = var.mg_id
  policy_definition_id = "/providers/Microsoft.Authorization/policyDefinitions/cccc23c7-8427-4f53-ad12-b6a63eb452b3"
  parameters = jsonencode({ listOfAllowedSKUs = { value = [
    "Standard_B2s", "Standard_B4ms", "Standard_D2s_v5", "Standard_D4s_v5", "Standard_D8s_v5",
    "Standard_E4s_v5", "Standard_E8s_v5", "Standard_F4s_v2"
  ] } })
}
