# Budgets: one cost budget per project (tag filter), alerting at 50/80/100/120 % of actual
# and 100 % of forecast. Amortized cost matches the dashboard's EffectiveCost.

resource "aws_sns_topic" "finops_alerts" {
  name              = "finops-budget-and-anomaly-alerts"
  kms_master_key_id = "alias/aws/sns"
}

data "aws_iam_policy_document" "sns_publish" {
  statement {
    actions   = ["SNS:Publish"]
    resources = [aws_sns_topic.finops_alerts.arn]
    principals {
      type        = "Service"
      identifiers = ["budgets.amazonaws.com", "costalerts.amazonaws.com"]
    }
  }
}

resource "aws_sns_topic_policy" "finops_alerts" {
  arn    = aws_sns_topic.finops_alerts.arn
  policy = data.aws_iam_policy_document.sns_publish.json
}

resource "aws_budgets_budget" "project" {
  for_each     = var.project_budgets
  name         = "project-${each.key}-monthly"
  budget_type  = "COST"
  limit_amount = tostring(each.value.monthly_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filter {
    name   = "TagKeyValue"
    values = ["user:project$${each.key}"]
  }

  cost_types {
    use_amortized   = true  # commitments spread over covered usage
    include_credit  = false # credits shown separately; they are passed through on billing
    include_refund  = false
    include_support = true
    include_tax     = true
  }

  dynamic "notification" {
    for_each = [50, 80, 100, 120]
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = notification.value >= 80 ? [each.value.owner_email, var.finops_email] : [each.value.owner_email]
      subscriber_sns_topic_arns  = notification.value >= 80 ? [aws_sns_topic.finops_alerts.arn] : []
    }
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [each.value.owner_email, var.finops_email]
    subscriber_sns_topic_arns  = [aws_sns_topic.finops_alerts.arn]
  }

  tags = { project = each.key, pricing = each.value.pricing, managed_by = "finops-terraform" }
}

# Catch-all: spend with no project tag. Anything here is unbillable until attributed.
resource "aws_budgets_budget" "untagged" {
  name         = "untagged-spend-monthly"
  budget_type  = "COST"
  limit_amount = "500"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filter {
    name   = "TagKeyValue"
    values = ["user:project$"] # empty value = resources without the tag
  }

  notification {
    comparison_operator       = "GREATER_THAN"
    threshold                 = 100
    threshold_type            = "PERCENTAGE"
    notification_type         = "ACTUAL"
    subscriber_sns_topic_arns = [aws_sns_topic.finops_alerts.arn]
  }
}
