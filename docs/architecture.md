# Architecture

## What changed from v1

| | v1 | v2 |
|---|---|---|
| Email to Drive | Apps Script, every 10 minutes | The same script, and it now starts the run |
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

1. **Intake.** List PDFs in the Drive inbox that the index hasn't seen.
2. **Exact duplicate.** Hash the bytes. If the hash is already indexed, record it as a duplicate and stop. No read, no cost.
3. **Read.** Send the PDF to the first model on the ladder. The answer must match `RECORD_SCHEMA` (`archivist/schema.py`).
4. **Check.** `archivist/checks.py`. If any check fails, the next model reads. Scans need two passing readings that agree.
5. **Same bill.** Same party, type, reference and amount as something filed: a duplicate.
6. **Rule.** `rules.csv` and `vendors.csv` give the folder. No rule means park, never guess.
7. **File.** Upload, read back, compare SHA-256. Refuse to overwrite.
8. **Index.** Write the record, the model that read it, the cost and the location.

The report for each run lists what was filed, what was parked and why, and which models read each document.

## Why the ladder starts cheap

The checks don't care which model wrote the record. If Haiku's figures are all printed in the document and add up, Sonnet would give the same answer for twenty times the price. The eval bears this out: every model reads every mock document correctly, and the ladder costs $0.0026 a document against $0.0394 for Opus alone.

The ladder earns its keep on documents a cheap model gets wrong. The planted-mistake eval shows six kinds of error that the checks catch and pass up the ladder, and three that they don't.

## What's tested and what isn't

Tested on every push, without network:

- The checks, the ladder, scan agreement, both kinds of duplicate, the rule tables, corrections and refiling.
- Local storage, including read-back and refusing to overwrite or write outside the store.
- The OneDrive adapter against a fake Graph API: upload, refusing to overwrite, and catching a bad read-back.
- The MCP server over stdio, both in unit tests and as a separate process in `examples/recon_questions.py`.
- The whole pipeline on 42 mock documents, with readings recorded from real runs of Haiku, Sonnet and Opus.

Not tested live:

- Microsoft Graph and Google Drive. The adapters follow the documented APIs and pass against fakes, but they haven't run against a real tenant or Drive in this repo.
- The OpenRouter provider. The model slugs in `archivist.json` should be checked against openrouter.ai/models before use.
- Uploads over 4 MB, which use Graph's upload session. The fake covers only the simple upload.
