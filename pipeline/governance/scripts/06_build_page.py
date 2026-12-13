#!/usr/bin/env python3
"""Build the shareable governance page from page_data.json and the config files.
Usage: python3 governance/scripts/06_build_page.py <finops_root>"""
import html
import json
import sys
from pathlib import Path

import pandas as pd

GOV = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve() / "governance"
d = json.loads((GOV / "page/page_data.json").read_text())
d["raci"] = pd.read_csv(GOV / "process/raci.csv").to_dict("split")
d["catalog"] = pd.read_csv(GOV / "process/approved_service_catalog.csv").fillna("").to_dict("records")
d["allow"] = pd.read_csv(GOV / "billing/allowability_matrix.csv").fillna("").to_dict("records")
files = ["iac/aws/budgets.tf", "iac/aws/anomaly_detection.tf", "iac/aws/budget_actions.tf",
         "iac/aws/policies/scp_cost_guardrails.json", "iac/aws/policies/tag_policy.json",
         "iac/aws/cloudformation/anomaly_detection.yaml", "iac/azure/budgets.tf", "iac/azure/policy.tf",
         "iac/azure/policy_la_daily_cap.json", "iac/gcp/budget.tf"]
code = "".join(
    f'<details><summary>{html.escape(f)}</summary><button class="cp" type="button">Copy</button>'
    f'<pre><code>{html.escape((GOV / f).read_text())}</code></pre></details>' for f in files)
tpl = (GOV / "scripts/page_template.html").read_text()
data = json.dumps(d, default=str).replace("</", "<\\/")
out = tpl.replace("/*DATA*/null", data).replace("<!--CODE-->", code)
(GOV / "page/governance.html").write_text(out)
print("wrote", GOV / "page/governance.html", len(out))
