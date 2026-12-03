# Eval results

Provider: `replay`. 42 mock documents, 41 unique (one is a byte-identical copy). The answer key is `mock/answer_key.csv`.

## What each model read, before any checks

| Model | Type | Party | Date | Amount | Currency | Reference | Cost / doc | Seconds / doc |
|---|---|---|---|---|---|---|---|---|
| Haiku 5.5 | 41/41 | 41/41 | 41/41 | 41/41 | 41/41 | 41/41 | $0.0010 | 5.6 |
| Sonnet 5.5 | 41/41 | 41/41 | 41/41 | 41/41 | 41/41 | 41/41 | $0.0201 | 5.7 |
| Opus 5.5 | 41/41 | 41/41 | 41/41 | 41/41 | 41/41 | 41/41 | $0.0403 | 6.2 |

## Filing the inbox end to end

| Setup | Right outcome | Wrong filings | Wrong figures indexed | Escalated | Reading cost | Cost / doc |
|---|---|---|---|---|---|---|
| Haiku 5.5 only | 38/42 | 0 | 0 | 0 | $0.0422 | $0.0010 |
| Sonnet 5.5 only | 38/42 | 0 | 0 | 0 | $0.8258 | $0.0197 |
| Opus 5.5 only | 38/42 | 0 | 0 | 0 | $1.6543 | $0.0394 |
| Ladder: Haiku → Sonnet → Opus | 42/42 | 0 | 0 | 4 | $0.1095 | $0.0026 |

## Planted mistakes

Each row plants one mistake in Haiku 5.5's reading of one document, then files the inbox with the ladder. Caught means the checks rejected the reading and a stronger model filed the document correctly.

| Mistake | Document | Result |
|---|---|---|
| total that is not on the document | NF-0412.pdf | caught |
| total before the credit was applied | modelforge-api-invoice-INV-77031.pdf | caught |
| invoice number off by two digits | BrightHire invoice BH-3310.pdf | caught |
| the reseller taken for the vendor | Tollgate invoice 1188-2093.pdf | caught |
| no total at all | Telcoline bill October 2026.pdf | caught |
| wrong amount read off a photo | IMG_4471.pdf | caught |
| day and month swapped | receipt_pixelboard_oct.pdf | **slips through** (known gap) |
| currency taken from the guide price | Cloudnote invoice CN-INV-2026-0931.pdf | **slips through** (known gap) |
| receipt called an invoice | Cloudnote-receipt-2026-10-01.pdf | **slips through** (known gap) |

### Haiku 5.5 only: outcomes that differ from the key

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree

### Sonnet 5.5 only: outcomes that differ from the key

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree

### Opus 5.5 only: outcomes that differ from the key

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
