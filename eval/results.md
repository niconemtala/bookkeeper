# Eval results

Provider: `replay`. 52 mock documents, 50 unique (one is a byte-identical copy). The answer key is `mock/answer_key.csv`.

## What each model read, before any checks

| Model | Type | Party | Date | Amount | Currency | Reference | Cost / doc | Seconds / doc |
|---|---|---|---|---|---|---|---|---|
| Haiku 5.5 | 50/50 | 50/50 | 49/50 | 49/50 | 47/50 | 49/50 | $0.0010 | 5.7 |
| Sonnet 5.5 | 50/50 | 50/50 | 50/50 | 50/50 | 49/50 | 50/50 | $0.0163 | 6.0 |
| Opus 5.5 | 50/50 | 50/50 | 50/50 | 50/50 | 48/50 | 50/50 | $0.0329 | 6.5 |

## Filing the inbox end to end

| Setup | Right outcome | Wrong filings | Wrong figures indexed | Escalated | Reading cost | Cost / doc |
|---|---|---|---|---|---|---|
| Haiku 5.5 only | 45/52 | 0 | 0 | 0 | $0.0487 | $0.0009 |
| Sonnet 5.5 only | 46/52 | 0 | 0 | 0 | $0.8174 | $0.0157 |
| Opus 5.5 only | 46/52 | 0 | 0 | 0 | $1.6473 | $0.0317 |
| Ladder: Haiku → Sonnet → Opus | 52/52 | 0 | 0 | 7 | $0.1691 | $0.0033 |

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
| Excel: digits swapped in the claim total | Expense claim - L Varga - Nov 2026.xlsx | caught |
| Word: VAT read as the total | Harbour Offices invoice INV-HO-19004.docx | caught |
| day and month swapped | receipt_pixelboard_oct.pdf | **slips through** (known gap) |
| currency taken from the guide price | Cloudnote invoice CN-INV-2026-0931.pdf | caught |
| receipt called an invoice | Cloudnote-receipt-2026-10-01.pdf | **slips through** (known gap) |

## Where the readings were wrong

| Model | Document | Field | Read | Answer key |
|---|---|---|---|---|
| Haiku 5.5 | Black Friday at Oakline.eml | currency | GBP |  |
| Haiku 5.5 | Board pack - Q3 2026.pptx | currency | GBP |  |
| Haiku 5.5 | Lumen Bio - pilot SOW v3.docx | total_amount | 20000 |  |
| Haiku 5.5 | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| Haiku 5.5 | Northbank_Statement_2026-10.pdf | reference | Statement no. 0034 | 0034 |
| Haiku 5.5 | image001.png | document_date | null |  |
| Sonnet 5.5 | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| Opus 5.5 | Board pack - Q3 2026.pptx | currency | GBP |  |
| Opus 5.5 | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |

### Haiku 5.5 only: outcomes that differ from the key

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- Lumen Bio - pilot SOW v3.docx: expected file to Legal/Contracts/Lumen Bio/2026-11-24 Lumen Bio - Contract (draft).docx, got parked no model produced a record that passes the checks: claude-haiku-5-5: reference 'SOW No. 1' is not printed on the document
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree

### Sonnet 5.5 only: outcomes that differ from the key

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree

### Opus 5.5 only: outcomes that differ from the key

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
