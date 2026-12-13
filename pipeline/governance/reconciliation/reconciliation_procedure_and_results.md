# Invoice-to-usage-to-general-ledger reconciliation (2026-11)

Monthly three-way match between what the provider's usage data says, what the vendor invoiced, and what Accounting posted. Vendor invoices and the general ledger are SYNTHETIC; usage comes from the portfolio's synthetic billing exports. Eight breaks are planted on purpose.

## Procedure (close + 3 business days)

1. **Usage total** per vendor from the native export (CUR 2.0, Azure EA export, GCP BigQuery export, Anthropic and OpenAI cost exports, SaaS seat and usage reports), using BilledCost so it is comparable to the invoice.
2. **Invoice total** from the AP system or vendor portal. Check invoice id, period, currency, and that credits appear.
3. **GL total** by vendor from the AP subledger, accruals and corporate-card feed, with account and charge code.
4. Compare usage vs invoice (vendor billing error, missing credit, seat count) and invoice vs GL (accrual, duplicate, missing invoice, wrong account or charge code). Tolerance: $1 or 0.1 %, whichever is larger.
5. For every difference: root cause, adjusting entry, billing impact, owner. Post adjusting entries before ODC invoicing.
6. Accounting signs off; the reconciliation, breaks and AJEs go in the month's audit folder.

## Result

| Vendor | Usage | Invoice | GL before | GL after | Breaks | Status |
|---|---|---|---|---|---|---|
| AWS | $61,101 | $61,101 | $58,978 | $61,101 | R1 | Tied after adjustments |
| Anthropic | $9,145 | $9,145 | $9,145 | $9,145 | R5 | Tied after adjustments |
| Atlassian | $16,923 | $16,923 | $16,923 | $16,923 | R7 | Dollars tie; quantity break open |
| Datadog | $7,469 | $7,469 | $10,481 | $7,469 | R8 | Tied after adjustments |
| GitHub | $16,970 | $16,970 | $33,940 | $16,970 | R3 | Tied after adjustments |
| Google Cloud | $3,779 | $3,779 | $3,851 | $3,779 | R4 | Tied after adjustments |
| Microsoft | $17,351 | $17,351 | $17,351 | $17,351 | R2 | Tied after adjustments |
| OpenAI | $417 | $417 | $0 | $417 | R6 | Tied after adjustments |
| PagerDuty | $3,977 | $3,977 | $3,977 | $3,977 | - | Tied |

## Breaks

| ID | Vendor | Type | Amount | Root cause | Resolution |
|---|---|---|---|---|---|
| R1 | AWS | Timing (accrual vs final invoice) | $2,123 | Nov 30 accrual used Cost Explorer, which lags ~24 h; final invoice GOV2026110417 includes Nov 30 usage. | True-up accrual to invoice in December; FinOps accrual now uses CUR through Nov 30 + 1-day run-rate. |
| R2 | Microsoft | Charge-code miscoding | $1,470 | MA-PFML-NonProd subscription mapped to IL UI charge code in the distribution file after a subscription rename. | Reclass IL-UI-PORTAL.ODC to MA-PFML.ODC; lock the subscription-to-charge-code map in reference/account_map.csv with change approval. |
| R3 | GitHub | Duplicate payable | $16,970 | Invoice keyed twice: once from the emailed PDF, once from the vendor portal upload. | Void duplicate AP-GH-2026-11-88123-DUP before the payment run; turn on duplicate invoice-number check in AP. |
| R4 | Google Cloud | Credit not posted | $73 | Sustained-use discount arrives as a credit line; AP posted gross charges only. | Post credit to IR&D (7400) against NAVA-LABS.IND. |
| R5 | Anthropic | Cost-pool misclassification | $1,595 | Whole invoice paid on corporate card and coded to overhead AI developer tools (6320). | Reclass va-claims-ai-eval workspace ($630.66) to 5210 VA-CLAIMS-AI.ODC and nava-labs-rnd ($964.68) to 7400 IR&D. |
| R6 | OpenAI | Unrecorded liability | $417 | Usage-based invoice not received by close. | Accrue from the organization costs export; reverse on invoice receipt. |
| R7 | Atlassian | Usage vs invoice (licence true-up) | $431 | 706 seats billed vs 688 active users; offboarded staff not deprovisioned. | Remove 18 seats before the next billing date; add IdP-driven deprovisioning. Monthly saving shown. |
| R8 | Datadog | Non-invoice spend in vendor account + unallowable | $3,012 | Corporate card charges for DASH conference posted to the Datadog software account. | Reclass $2,400.00 registrations to 6400 training & conferences (FAR 31.205-43/44); $612.40 vendor dinner to 7900 unallowable entertainment (FAR 31.205-14). |

## Files
- `vendor_invoices_2026-11.csv`: synthetic invoice headers.
- `general_ledger_2026-11.csv`: synthetic GL detail (22 lines) with account, charge code and source.
- `three_way_reconciliation_2026-11.csv`: the table above.
- `breaks_2026-11.csv`: root cause, resolution, billing impact and owner.
- `adjusting_entries_2026-11.csv`: 21 AJE lines that clear the breaks.

## Controls added because of these breaks
- AP duplicate check on vendor + invoice number (R3).
- Accrual from CUR through the last day plus a one-day run-rate, not Cost Explorer at close (R1).
- Subscription-to-charge-code map under change control, validated against `reference/account_map.csv` every month (R2).
- Credits posted from the billing export, not only from invoice PDFs (R4).
- AI usage invoiced to one card is split by workspace before posting (R5).
- IdP-driven SaaS deprovisioning (R7).
- Corporate-card merchant codes for software vendors routed to FinOps review (R8).
