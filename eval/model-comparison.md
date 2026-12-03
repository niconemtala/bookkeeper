# Claude, GPT and Gemini on the archivist

Same 52 mock files, same prompt, same JSON schema, same checks. Claude readings came through Claude Code; GPT, Gemini and Claude (API) through OpenRouter (`record.py --provider openrouter`), December 2026. Claude Code adds its own prompt to every call, so the same Claude model costs about twice as much there; compare GPT and Gemini with the (API) rows. Costs are what each route reported. Replayed offline by `python3 compare.py`.

## What each model read, before any checks (50 unique files)

| Model | Type | Party | Date | Amount | Currency | Reference | Failed to answer | Cost / doc | Seconds / doc |
|---|---|---|---|---|---|---|---|---|---|
| Claude Haiku 5.5 (Claude Code) | 50 | 50 | 49 | 49 | 47 | 49 | 0 | $0.0010 | 5.7 |
| Claude Sonnet 5.5 (Claude Code) | 50 | 50 | 50 | 50 | 49 | 50 | 0 | $0.0163 | 6.0 |
| Claude Opus 5.5 (Claude Code) | 50 | 50 | 50 | 50 | 48 | 50 | 0 | $0.0329 | 6.5 |
| Claude Haiku 5.5 (API) | 50 | 50 | 50 | 50 | 47 | 50 | 0 | $0.0005 | 2.7 |
| Claude Sonnet 5.5 (API) | 50 | 50 | 50 | 50 | 49 | 50 | 0 | $0.0079 | 2.0 |
| GPT-6 Luna | 50 | 49 | 49 | 50 | 47 | 50 | 0 | $0.0002 | 3.8 |
| GPT-6.2 Sol | 50 | 50 | 49 | 50 | 46 | 50 | 0 | $0.0033 | 3.4 |
| GPT-6.2 Astra | 50 | 50 | 49 | 50 | 46 | 50 | 0 | $0.0137 | 4.6 |
| Gemini 3.5 Flash-Lite | 50 | 48 | 48 | 50 | 49 | 50 | 0 | $0.0008 | 1.6 |
| Gemini 3.8 Flash | 50 | 50 | 50 | 50 | 49 | 50 | 0 | $0.0050 | 9.9 |
| Gemini 4 Hydrogen | 50 | 50 | 49 | 50 | 48 | 50 | 0 | $0.0078 | 5.3 |
| Gemini 4 Neon | 48 | 48 | 48 | 48 | 47 | 48 | 2 | $0.0192 | 13.8 |

## Filing the inbox end to end

A single model can never file the five scans and photos: the checks want two models to agree on a scan. So 46/52 is the ceiling for any one model on its own.

| Setup | Right outcome | Wrong filings | Wrong figures indexed | Escalated | Cost / doc | Planted mistakes caught |
|---|---|---|---|---|---|---|
| Claude Haiku 5.5 (Claude Code) only | 45/52 | 0 | 0 | 0 | $0.0009 |  |
| Claude Sonnet 5.5 (Claude Code) only | 46/52 | 0 | 0 | 0 | $0.0157 |  |
| Claude Opus 5.5 (Claude Code) only | 46/52 | 0 | 0 | 0 | $0.0317 |  |
| Claude Haiku 5.5 (API) only | 46/52 | 0 | 0 | 0 | $0.0005 |  |
| Claude Sonnet 5.5 (API) only | 46/52 | 0 | 0 | 0 | $0.0076 |  |
| GPT-6 Luna only | 46/52 | 0 | 0 | 0 | $0.0002 |  |
| GPT-6.2 Sol only | 45/52 | 0 | 1 | 0 | $0.0032 |  |
| GPT-6.2 Astra only | 45/52 | 0 | 1 | 0 | $0.0131 |  |
| Gemini 3.5 Flash-Lite only | 45/52 | 1 | 0 | 0 | $0.0008 |  |
| Gemini 3.8 Flash only | 46/52 | 0 | 0 | 0 | $0.0048 |  |
| Gemini 4 Hydrogen only | 46/52 | 0 | 0 | 0 | $0.0075 |  |
| Gemini 4 Neon only | 44/52 | 0 | 0 | 0 | $0.0185 |  |
| Claude: Haiku → Sonnet → Opus (all Claude Code, the main eval) | 52/52 | 0 | 0 | 7 | $0.0033 | 9/11 |
| Claude: Haiku → Sonnet → Opus (API, Opus via Claude Code) | 52/52 | 0 | 0 | 6 | $0.0013 | 9/11 |
| GPT: Luna → Sol → Astra | 52/52 | 0 | 0 | 6 | $0.0007 | 9/11 |
| Gemini: Flash-Lite → Hydrogen → Neon | 50/52 | 1 | 0 | 6 | $0.0023 | 9/11 |
| Mixed: GPT Luna → Claude Sonnet → Claude Opus | 52/52 | 0 | 0 | 6 | $0.0010 | 9/11 |
| Mixed: Gemini Flash-Lite → Claude Sonnet → Claude Opus | 51/52 | 1 | 0 | 6 | $0.0020 | 9/11 |
| Mixed: GPT Luna → Claude Haiku → Claude Sonnet | 52/52 | 0 | 0 | 6 | $0.0002 | 9/11 |
| Mixed: Claude Haiku → GPT Luna → Claude Sonnet | 51/52 | 0 | 0 | 6 | $0.0005 | 9/11 |
| Mixed: GPT Luna → Gemini Flash-Lite → Claude Sonnet | 50/52 | 0 | 0 | 6 | $0.0004 | 9/11 |
| Mixed: GPT Luna → Gemini Hydrogen → Claude Opus | 52/52 | 0 | 0 | 6 | $0.0015 | 9/11 |
| Mixed: Claude Haiku → GPT Sol → Claude Opus | 52/52 | 0 | 0 | 6 | $0.0010 | 9/11 |

## Where GPT and Gemini read a field wrong

| Model | Document | Field | Read | Answer key |
|---|---|---|---|---|
| GPT-6 Luna | Black Friday at Oakline.eml | currency | GBP |  |
| GPT-6 Luna | Board pack - Q3 2026.pptx | currency | GBP |  |
| GPT-6 Luna | Harbour Offices community newsletter - October.pdf | document_date |  | 2026-10-01 |
| GPT-6 Luna | IMG_4630.pdf | party | Old Street Kiosk | Lunchbox |
| GPT-6 Luna | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| GPT-6.2 Sol | Black Friday at Oakline.eml | currency | GBP |  |
| GPT-6.2 Sol | Board pack - Q3 2026.pptx | currency | GBP |  |
| GPT-6.2 Sol | Harbour Offices community newsletter - October.pdf | document_date | 2026-10 | 2026-10-01 |
| GPT-6.2 Sol | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| GPT-6.2 Sol | Northbank_Statement_2026-10.pdf | currency | None | GBP |
| GPT-6.2 Astra | Black Friday at Oakline.eml | currency | GBP |  |
| GPT-6.2 Astra | Board pack - Q3 2026.pptx | currency | GBP |  |
| GPT-6.2 Astra | Harbour Offices community newsletter - October.pdf | document_date | 2026-10 | 2026-10-01 |
| GPT-6.2 Astra | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| GPT-6.2 Astra | Northbank_Statement_2026-10.pdf | currency | None | GBP |
| Gemini 3.5 Flash-Lite | IMG_4471.pdf | party | Old Street Kiosk | Lunchbox |
| Gemini 3.5 Flash-Lite | IMG_4630.pdf | party | Old Street Kiosk | Lunchbox |
| Gemini 3.5 Flash-Lite | Invoice CH-55190.pdf | document_date | 2026-05-11 | 2026-11-05 |
| Gemini 3.5 Flash-Lite | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| Gemini 3.5 Flash-Lite | image001.png | document_date | null |  |
| Gemini 3.8 Flash | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| Gemini 4 Hydrogen | Board pack - Q3 2026.pptx | currency | GBP |  |
| Gemini 4 Hydrogen | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |
| Gemini 4 Hydrogen | image001.png | document_date | unknown |  |
| Gemini 4 Neon | BrightHire invoice BH-3310.pdf | doc_type | None | invoice |
| Gemini 4 Neon | BrightHire invoice BH-3310.pdf | party | None | BrightHire |
| Gemini 4 Neon | BrightHire invoice BH-3310.pdf | document_date | None | 2026-10-20 |
| Gemini 4 Neon | BrightHire invoice BH-3310.pdf | total_amount | None | 3200.00 |
| Gemini 4 Neon | BrightHire invoice BH-3310.pdf | currency | None | GBP |
| Gemini 4 Neon | BrightHire invoice BH-3310.pdf | reference | None | BH-3310 |
| Gemini 4 Neon | Harbour Offices - deposit demand INV-HO-18262.pdf | doc_type | None | invoice |
| Gemini 4 Neon | Harbour Offices - deposit demand INV-HO-18262.pdf | party | None | Harbour Offices |
| Gemini 4 Neon | Harbour Offices - deposit demand INV-HO-18262.pdf | document_date | None | 2026-09-28 |
| Gemini 4 Neon | Harbour Offices - deposit demand INV-HO-18262.pdf | total_amount | None | 1620.00 |
| Gemini 4 Neon | Harbour Offices - deposit demand INV-HO-18262.pdf | currency | None | GBP |
| Gemini 4 Neon | Harbour Offices - deposit demand INV-HO-18262.pdf | reference | None | INV-HO-18262 |
| Gemini 4 Neon | Lumen Bio - pilot SOW v3.docx | currency | GBP |  |

## Outcomes that differ from the key

### Claude Haiku 5.5 (Claude Code) only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- Lumen Bio - pilot SOW v3.docx: expected file to Legal/Contracts/Lumen Bio/2026-11-24 Lumen Bio - Contract (draft).docx, got parked no model produced a record that passes the checks: claude-haiku-5-5: reference 'SOW No. 1' is not printed on the document
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-haiku-5-5: scan: needs a second model to agree

### Claude Sonnet 5.5 (Claude Code) only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-sonnet-5-5: scan: needs a second model to agree

### Claude Opus 5.5 (Claude Code) only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: claude-opus-5-5: scan: needs a second model to agree

### Claude Haiku 5.5 (API) only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: anthropic/claude-haiku-5.5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: anthropic/claude-haiku-5.5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: anthropic/claude-haiku-5.5: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: anthropic/claude-haiku-5.5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: anthropic/claude-haiku-5.5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: anthropic/claude-haiku-5.5: scan: needs a second model to agree

### Claude Sonnet 5.5 (API) only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: anthropic/claude-sonnet-5.5: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: anthropic/claude-sonnet-5.5: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: anthropic/claude-sonnet-5.5: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: anthropic/claude-sonnet-5.5: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: anthropic/claude-sonnet-5.5: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: anthropic/claude-sonnet-5.5: scan: needs a second model to agree

### GPT-6 Luna only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: openai/gpt-6-luna: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: openai/gpt-6-luna: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: openai/gpt-6-luna: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: openai/gpt-6-luna: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: openai/gpt-6-luna: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: openai/gpt-6-luna: scan: needs a second model to agree

### GPT-6.2 Sol only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-sol: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-sol: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-sol: scan: needs a second model to agree
- Northbank_Statement_2026-10.pdf: filed in the right place, but the index holds a wrong currency
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: openai/gpt-6.2-sol: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: openai/gpt-6.2-sol: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-sol: scan: needs a second model to agree

### GPT-6.2 Astra only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-astra: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-astra: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-astra: scan: needs a second model to agree
- Northbank_Statement_2026-10.pdf: filed in the right place, but the index holds a wrong currency
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: openai/gpt-6.2-astra: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: openai/gpt-6.2-astra: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: openai/gpt-6.2-astra: scan: needs a second model to agree

### Gemini 3.5 Flash-Lite only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: google/gemini-3.5-flash-lite: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: google/gemini-3.5-flash-lite: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: google/gemini-3.5-flash-lite: scan: needs a second model to agree
- Invoice CH-55190.pdf: expected file to Finance/Bills/2026/Software & apps/2026-11-05 Codeharbor - Invoice CH-55190.pdf, got filed Finance/Bills/2026/Software & apps/2026-05-11 Codeharbor - Invoice CH-55190.pdf
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: google/gemini-3.5-flash-lite: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: google/gemini-3.5-flash-lite: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: google/gemini-3.5-flash-lite: scan: needs a second model to agree

### Gemini 3.8 Flash only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: google/gemini-3.8-flash: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: google/gemini-3.8-flash: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: google/gemini-3.8-flash: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: google/gemini-3.8-flash: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: google/gemini-3.8-flash: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: google/gemini-3.8-flash: scan: needs a second model to agree

### Gemini 4 Hydrogen only

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: google/gemini-4-hydrogen: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: google/gemini-4-hydrogen: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: google/gemini-4-hydrogen: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: google/gemini-4-hydrogen: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: google/gemini-4-hydrogen: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: google/gemini-4-hydrogen: scan: needs a second model to agree

### Gemini 4 Neon only

- BrightHire invoice BH-3310.pdf: expected file to Finance/Bills/2026/Recruitment/2026-10-20 BrightHire - Invoice BH-3310.pdf, got parked no model produced a record that passes the checks: google/gemini-4-neon: TypeError: the JSON object must be str, bytes or bytearray, not NoneType
- Harbour Offices - deposit demand INV-HO-18262.pdf: expected file to Finance/Bills/2026/Rent/2026-09-28 Harbour Offices - Invoice INV-HO-18262.pdf, got parked no model produced a record that passes the checks: google/gemini-4-neon: TypeError: the JSON object must be str, bytes or bytearray, not NoneType
- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no model produced a record that passes the checks: google/gemini-4-neon: scan: needs a second model to agree
- IMG_4502.pdf: expected file to Finance/Bills/2026/Meals/2026-10-14 Lunchbox - Receipt 0412-266.pdf, got parked no model produced a record that passes the checks: google/gemini-4-neon: scan: needs a second model to agree
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no model produced a record that passes the checks: google/gemini-4-neon: scan: needs a second model to agree
- WhatsApp Image 2026-11-12 at 13.02.41.jpeg: expected file to Finance/Bills/2026/Meals/2026-11-12 Lunchbox - Receipt 0412-512.jpeg, got parked no model produced a record that passes the checks: google/gemini-4-neon: scan: needs a second model to agree
- image001.png: expected skip, got parked no model produced a record that passes the checks: google/gemini-4-neon: scan: needs a second model to agree
- scan0007.pdf: expected file to Finance/Bills/2026/Legal & professional/2026-09-30 Fairway Accountants - Invoice FW-2026-097.pdf, got parked no model produced a record that passes the checks: google/gemini-4-neon: scan: needs a second model to agree

### Gemini: Flash-Lite → Hydrogen → Neon

- Invoice CH-55190.pdf: expected file to Finance/Bills/2026/Software & apps/2026-11-05 Codeharbor - Invoice CH-55190.pdf, got filed Finance/Bills/2026/Software & apps/2026-05-11 Codeharbor - Invoice CH-55190.pdf
- image001.png: expected skip, got parked no model produced a record that passes the checks: google/gemini-3.5-flash-lite: scan: needs a second model to agree; google/gemini-4-hydrogen: scan: disagrees with the earlier reading; google/gemini-4-neon: scan: disagrees with the earlier reading

### Mixed: Gemini Flash-Lite → Claude Sonnet → Claude Opus

- Invoice CH-55190.pdf: expected file to Finance/Bills/2026/Software & apps/2026-11-05 Codeharbor - Invoice CH-55190.pdf, got filed Finance/Bills/2026/Software & apps/2026-05-11 Codeharbor - Invoice CH-55190.pdf

### Mixed: Claude Haiku → GPT Luna → Claude Sonnet

- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no category for Old Street Kiosk: a new vendor

### Mixed: GPT Luna → Gemini Flash-Lite → Claude Sonnet

- IMG_4471.pdf: expected file to Finance/Bills/2026/Meals/2026-10-06 Lunchbox - Receipt 0412-118.pdf, got parked no category for Old Street Kiosk: a new vendor
- IMG_4630.pdf: expected file to Finance/Bills/2026/Meals/2026-10-27 Lunchbox - Receipt 0412-397.pdf, got parked no category for Old Street Kiosk: a new vendor
