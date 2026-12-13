# Cost Anomaly Detection: one AWS-managed service monitor, one per linked account, and a
# custom monitor per project cost-allocation tag. Alerts when impact >= $100 AND >= 40 %
# (the same rule the backtest in controls/anomaly_detection_backtest.csv replays).

resource "aws_ce_anomaly_monitor" "services" {
  name              = "all-services"
  monitor_type      = "DIMENSIONAL"
  monitor_dimension = "SERVICE"
}

resource "aws_ce_anomaly_monitor" "linked_accounts" {
  name              = "linked-accounts"
  monitor_type      = "DIMENSIONAL"
  monitor_dimension = "LINKED_ACCOUNT"
}

resource "aws_ce_anomaly_monitor" "project_tag" {
  for_each     = var.project_budgets
  name         = "project-${each.key}"
  monitor_type = "CUSTOM"
  monitor_specification = jsonencode({
    Tags = { Key = "project", Values = [each.key], MatchOptions = ["EQUALS"] }
  })
}

# Daily digest to FinOps by email
resource "aws_ce_anomaly_subscription" "daily_digest" {
  name      = "finops-daily-digest"
  frequency = "DAILY"
  monitor_arn_list = concat(
    [aws_ce_anomaly_monitor.services.arn, aws_ce_anomaly_monitor.linked_accounts.arn],
    [for m in aws_ce_anomaly_monitor.project_tag : m.arn]
  )
  subscriber {
    type    = "EMAIL"
    address = var.finops_email
  }
  threshold_expression {
    dimension {
      key           = "ANOMALY_TOTAL_IMPACT_ABSOLUTE"
      match_options = ["GREATER_THAN_OR_EQUAL"]
      values        = ["100"]
    }
  }
}

# Immediate alerts to SNS (-> AWS Chatbot / Slack #finops-alerts, and the ticket webhook)
resource "aws_ce_anomaly_subscription" "immediate" {
  name      = "finops-immediate"
  frequency = "IMMEDIATE"
  monitor_arn_list = concat(
    [aws_ce_anomaly_monitor.services.arn, aws_ce_anomaly_monitor.linked_accounts.arn],
    [for m in aws_ce_anomaly_monitor.project_tag : m.arn]
  )
  subscriber {
    type    = "SNS"
    address = aws_sns_topic.finops_alerts.arn
  }
  threshold_expression {
    and {
      dimension {
        key           = "ANOMALY_TOTAL_IMPACT_ABSOLUTE"
        match_options = ["GREATER_THAN_OR_EQUAL"]
        values        = ["100"]
      }
    }
    and {
      dimension {
        key           = "ANOMALY_TOTAL_IMPACT_PERCENTAGE"
        match_options = ["GREATER_THAN_OR_EQUAL"]
        values        = ["40"]
      }
    }
  }
  depends_on = [aws_sns_topic_policy.finops_alerts]
}
