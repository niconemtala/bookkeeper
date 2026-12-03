# Architecture

## What changed from v1

| | v1 | v2 |
|---|---|---|
| Email to Drive | Apps Script, every 10 minutes, PDFs only | The same script: every business attachment, and it now starts the run |
| Formats | PDF | PDF, photos, Word, Excel, PowerPoint, and receipt emails with no attachment. Anything else is parked for a person |
| Where it runs | A Claude skill on my Mac, 08:00 daily | GitHub Actions, when PDFs arrive and once a day |
| Writing to SharePoint | Through the OneDrive folder synced to the laptop | Microsoft Graph, from anywhere |
| What the model does | Everything: reads, decides, moves files | Reads the PDF into a fixed schema. Nothing else |
| Model choice | Sonnet, Haiku for easy documents (the model judged which) | Haiku, then Sonnet, then Opus, moving up only when code rejects a reading |
| Checking | The model checked itself | Code checks every figure against the PDF's text |
| File integrity | One PDF corrupted passing through the model's context | Bytes never go through the model. Every upload is read back and hashed |
| Duplicates | By filename | By content hash before reading, and by bill after |
| Corrections | Edited the skill's instructions | A row in `rules.csv` or `vendors.csv` |
| Memory | A Document Register page in Notion | SQLite index behind an MCP server |
| Measured | No | An eval with an answer key, run on every push |

## One run

1. **Intake.** List files in the Drive inbox that the index hasn't seen.
2. **Exact duplicate.** Hash the bytes. If the hash is already indexed, record it as a duplicate and stop. No read, no cost.
3. **Format.** A format the models can't take (HEIC, zip, old .doc) is parked with a note, without a read. Word, Excel and PowerPoint files go to the model as their text (`archivist/formats.py`); PDFs and photos go as they are.
4. **Read.** Send it to the first model on the ladder. The answer must match `RECORD_SCHEMA` (`archivist/schema.py`).
5. **Check.** `archivist/checks.py`. If any check fails, the next model reads. Scans need two passing readings that agree.
6. **Same bill.** Same party, type, reference and amount as something filed: a duplicate.
7. **Rule.** `rules.csv` and `vendors.csv` give the folder. No rule means park, never guess.
8. **File.** Upload the original file under its new name, read back, compare SHA-256. Refuse to overwrite.
9. **Index.** Write the record, the model that read it, the cost and the location.

The report for each run lists what was filed, what was parked and why, and which models read each document.

## Why the ladder starts cheap

The checks don't care which model wrote the record. If Haiku's figures are all printed in the document and add up, Sonnet would give the same answer for twenty times the price. The eval bears this out: the ladder files every mock document correctly for $0.0033 a document, against $0.0317 for Opus alone.

The ladder earns its keep on documents a cheap model gets wrong. The planted-mistake eval shows nine kinds of error that the checks catch and pass up the ladder, and two that they don't.

## What's tested and what isn't

Tested on every push, without network:

- The checks, the ladder, scan agreement, both kinds of duplicate, the rule tables, corrections and refiling.
- Reading Word paragraphs and tables, Excel sheets with date cells, and PowerPoint slides in order. Unreadable formats park without a read; the original extension is kept.
- Local storage, including read-back and refusing to overwrite or write outside the store.
- The OneDrive adapter against a fake Graph API: upload, refusing to overwrite, and catching a bad read-back.
- The MCP server over stdio, both in unit tests and as a separate process in `examples/recon_questions.py`.
- The whole pipeline on 52 mock files in seven formats, with readings recorded from real runs of Haiku, Sonnet and Opus.

Not tested live:

- Microsoft Graph and Google Drive. The adapters follow the documented APIs and pass against fakes, but they haven't run against a real tenant or Drive in this repo.
- The OpenRouter provider. The model slugs in `archivist.json` should be checked against openrouter.ai/models before use.
- Uploads over 4 MB, which use Graph's upload session. The fake covers only the simple upload.
- The Apps Script's receipt-email search. It matches on subject words, so a receipt with an unusual subject is missed and a promotion with "your order" in it is read and skipped.
- Office files from the wild. The mock ones are written by `mock/ooxml.py` and checked to open in LibreOffice; real files from Word and Excel carry more structure (merged cells, text boxes, embedded images) that the readers skip.
