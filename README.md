# FinOps portfolio

A working FinOps portfolio for a government digital services firm: a multi-cloud spend dashboard, a monthly spend review deck, an FY27 budget and forecast, cost governance and contract billing controls, and two research decks on Nava PBC built from public sources.

**Live site:** https://hoylephilc.github.io/finops-portfolio/

## What is real and what is synthetic

- **Real, public data:** program names, contract vehicles, award IDs, pricing types and federal obligations, from the USAspending.gov API and Nava's public announcements.
- **Synthetic data:** all cloud, SaaS tool and AI token spend, accounts, budgets, invoices, ledger entries and alerts. Generated in each provider's native export format for a firm of about 700 people. None of it is Nava's data.

Revenue and margin figures about Nava are the author's estimates from public information, not figures reported by Nava.

## Layout

| Path | What it is |
|---|---|
| `docs/index.html` | Landing page |
| `docs/dashboard/` | Interactive spend dashboard |
| `docs/forecast/` | FY27 budget, forecast and savings backlog |
| `docs/governance/` | Governance, controls and billing |
| `docs/decks/*/` | Slide decks (arrow keys or click to advance; PDF in each folder) |
| `docs/downloads/` | Excel workbooks and cost guardrails as code (Terraform, policies) |
| `tools/build_site.py` | Rebuilds the site from the project's working folder |

GitHub Pages serves the `docs/` folder from `main`.

## Disclaimer

Independent analysis prepared as a portfolio piece. Not affiliated with, employed by or endorsed by Nava PBC, and no Nava internal data is used.
