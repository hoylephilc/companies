# GCP budgets for Nava Labs IR&D projects (SYNTHETIC billing account id).
# Budgets alert only; the Pub/Sub topic lets a Cloud Function cap the sandbox project
# (disable billing) at 120 %, which is acceptable for a sandbox and never for production.

terraform {
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.10" }
  }
}

variable "billing_account" { default = "01ABCD-234EFG-56HIJK" }

resource "google_pubsub_topic" "budget_events" {
  name    = "finops-budget-events"
  project = "nava-labs-genai"
}

resource "google_billing_budget" "labs" {
  for_each        = { "nava-labs-genai" = 4500, "nava-labs-sandbox" = 1500 }
  billing_account = var.billing_account
  display_name    = "budget-${each.key}"

  budget_filter {
    projects               = ["projects/${each.key}"]
    credit_types_treatment = "INCLUDE_ALL_CREDITS"
    calendar_period        = "MONTH"
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(each.value)
    }
  }

  threshold_rules { threshold_percent = 0.5 }
  threshold_rules { threshold_percent = 0.8 }
  threshold_rules { threshold_percent = 1.0 }
  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "FORECASTED_SPEND"
  }
  threshold_rules { threshold_percent = 1.2 }

  all_updates_rule {
    pubsub_topic                     = google_pubsub_topic.budget_events.id
    disable_default_iam_recipients   = false
    monitoring_notification_channels = []
  }
}
