# Budget action: at 120 % of the non-prod budget, attach a deny-new-compute SCP to the
# non-prod OU. Requires approval (manual) so a human confirms before delivery is affected.

resource "aws_budgets_budget" "nonprod" {
  name         = "nonprod-shared-monthly"
  budget_type  = "COST"
  limit_amount = "12000"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  cost_filter {
    name   = "LinkedAccount"
    values = ["210000000003"] # nonprod-shared (synthetic)
  }
}

resource "aws_organizations_policy" "nonprod_freeze" {
  name    = "finops-nonprod-freeze"
  type    = "SERVICE_CONTROL_POLICY"
  content = file("${path.module}/policies/scp_nonprod_freeze.json")
}

data "aws_iam_policy_document" "budgets_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["budgets.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "budget_action" {
  name               = "finops-budget-action"
  assume_role_policy = data.aws_iam_policy_document.budgets_assume.json
}

resource "aws_iam_role_policy_attachment" "budget_action" {
  role       = aws_iam_role.budget_action.name
  policy_arn = "arn:aws:iam::aws:policy/aws-service-role/AWSBudgetsActionsRolePolicyForResourceAdministrationWithSSM"
}

resource "aws_budgets_budget_action" "nonprod_freeze" {
  budget_name        = aws_budgets_budget.nonprod.name
  action_type        = "APPLY_SCP_POLICY"
  approval_model     = "MANUAL"
  notification_type  = "ACTUAL"
  execution_role_arn = aws_iam_role.budget_action.arn

  action_threshold {
    action_threshold_type  = "PERCENTAGE"
    action_threshold_value = 120
  }

  definition {
    scp_action_definition {
      policy_id  = aws_organizations_policy.nonprod_freeze.id
      target_ids = [var.nonprod_ou_id]
    }
  }

  subscriber {
    address           = var.finops_email
    subscription_type = "EMAIL"
  }
}
