# Archivist

![eval](https://github.com/niconemtala/archivist/actions/workflows/ci.yml/badge.svg)

Every PDF that arrives by email gets read, checked, named and filed in the right folder, with nobody's laptop switched on. When the reconciliation agent finds a bank line with no paperwork behind it, it asks the archivist, which looks the document up in its index.

This is version 2. Version 1 ran as a Claude skill on my Mac: a Google Apps Script saved email PDFs to Drive, and each morning Claude read them and filed them into SharePoint through the OneDrive folder synced to my laptop. It worked, but it only ran when the laptop was on, and the model did everything, including moving files. Once, a PDF got corrupted on its way through the model's context. Version 2 keeps the Apps Script and moves everything else to code.

All documents here are invented. The company is Fernhill Analytics, and its vendors match the bank lines in [recon-agent](https://github.com/niconemtala/recon-agent).

## How it works

```mermaid
flowchart LR
    A[Gmail] -->|Apps Script, every 10 min| B[Drive: Email PDFs/YYYY-MM]
    B -->|repository_dispatch| C[GitHub Actions run]
    C --> D{Same bytes<br>already filed?}
    D -->|yes| X[Duplicate, no read]
    D -->|no| E[Read: Haiku]
    E --> F{Checks pass?}
    F -->|no| G[Read: Sonnet, then Opus]
    G --> F
    F -->|nobody passes| P[Parked for a person]
    F -->|yes| H[Rule table picks the folder]
    H -->|no rule| P
    H --> I[Upload to OneDrive, read back, compare SHA-256]
    I --> J[(Index)]
    J -->|MCP: find_document| K[Recon agent]
```

The model does one thing: it reads the PDF and returns a record with a fixed JSON schema (type, party, date, reference, currency, subtotal, tax, adjustments, total, signed, summary). It never moves a file or picks a folder. Code does the rest:

- **Checks.** The total, reference and party must be printed in the PDF's text. Subtotal plus tax plus adjustments must equal the total. An invoice needs a total and a reference. If the document names a vendor we know but the record names one we don't, the model probably took the reseller for the vendor.
- **The ladder.** Haiku reads first. If its record fails a check, Sonnet reads it, then Opus. If none pass, the document is parked with the reasons. A cheap model can go first because it doesn't have to be trusted, only checked.
- **Scans and photos.** These have no text to check against, so a reading only counts when two models pass the checks and agree.
- **Duplicates.** Identical bytes are caught before any read, so they cost nothing. A reminder copy of the same bill (same party, type, reference and amount) is caught after the read.
- **Rules.** `rules.csv` maps document types to folders and `vendors.csv` maps vendors to categories. A new vendor is parked, not guessed. When a person files it, `archivist.py correct` adds a row, so the next one files itself.
- **Storage.** Files go to OneDrive or SharePoint through Microsoft Graph. Every upload is read back and compared by SHA-256. Nothing is overwritten or deleted.
- **Index.** SQLite, kept next to the files in OneDrive between runs. An MCP server exposes `find_document`, `get_document` and `list_parked`.

## Results

`python3 eval.py` files the 42 mock documents against an answer key and fails CI if anything regresses. It replays recorded readings from real model runs, so it is free and gives the same answer every time. [Full results](eval/results.md).

| Setup | Right outcome | Wrong filings | Cost per document |
|---|---|---|---|
| Haiku only | 38/42 | 0 | $0.0010 |
| Sonnet only | 38/42 | 0 | $0.0197 |
| Opus only | 38/42 | 0 | $0.0394 |
| **Ladder: Haiku → Sonnet → Opus** | **42/42** | **0** | **$0.0026** |

Every model read all 41 unique documents correctly. The single-model setups miss the same four, which are photos and scans: with one model there is no second reading to agree with, so they park instead of filing. The ladder files all 42 for about a fifteenth of the cost of Opus alone. Costs are from Claude Code's headless runs and include its own prompt overhead, so a direct API call costs less.

The mock documents turned out easy for every model, which means the eval alone doesn't show the checks working. So it also plants mistakes in Haiku's reading and checks what happens:

| Planted mistake | Result |
|---|---|
| A total that isn't on the document | caught |
| The total before a credit was applied | caught |
| An invoice number off by two digits | caught |
| The reseller taken for the vendor | caught |
| No total at all | caught |
| A wrong amount read off a photo | caught |
| Day and month swapped | slips through |
| Currency taken from a guide price in another currency | slips through |
| A receipt called an invoice | slips through |

The last three are known gaps. The swapped date is still a real date. The guide price is printed on the document, so the grounding check passes. And a receipt that's called an invoice files to the same folder under a different label. Each would need a different check: a date that matches the filename or email date, a currency rule per vendor, and a stricter type check. CI fails if any of the first six stops being caught.

## Answering the reconciliation agent

`examples/recon_questions.py` starts the MCP server as a separate process and asks it about the ten bank lines recon-agent parked. It finds paperwork for eight of them ([answers](examples/recon_answers.md)). For example:

- **B030**, £126 "Transaction": invoice NF-0412 from Namefold, a quarterly domains plan. The card shows up on statements as "Transaction".
- **C012**, the same £126 back after 32 days. Recon's stored rule said Namefold billed quarterly, so it parked the line. Invoice NF-0466 shows the plan moved to monthly.
- **B027**, Relaywire INV-2207 paid twice: the invoice and the credit note refunding the second payment.

The other two are a payroll run and an expense refund to a person, which have no bill. The archivist says so and doesn't guess.

## Run it

```bash
python3 -m unittest discover tests      # 30 tests, no network
python3 eval.py                         # the eval, from recorded readings
python3 archivist.py run --provider replay
python3 archivist.py status
python3 archivist.py find --amount 126 --around 2026-11-17
python3 archivist.py correct D0040 --category "Print & stationery"
python3 examples/recon_questions.py
```

No dependencies for any of that. Reading new documents needs a provider, set in `archivist.json` or with `ARCHIVIST_PROVIDER`:

| Provider | What it uses | Needs |
|---|---|---|
| `anthropic` | The Claude API | `pip install anthropic`, `ANTHROPIC_API_KEY` |
| `openrouter` | Any model on OpenRouter, so the eval can compare others | `OPENROUTER_API_KEY` |
| `claude-code` | Claude Code in headless mode, on a Claude plan | `claude` signed in |
| `replay` | Recorded readings | nothing |

To compare models: `python3 record.py --provider openrouter --models <slug>`, add the slug to the ladder in `archivist.json`, then `python3 eval.py`.

## Running it for real

- [docs/architecture.md](docs/architecture.md): v1 to v2, and what is and isn't tested.
- [docs/onedrive-setup.md](docs/onedrive-setup.md): the Microsoft app registration, the Google service account and the GitHub secrets.
- [docs/run-on-your-plan.md](docs/run-on-your-plan.md): running it as a scheduled Claude Code task on a Claude plan, with no API key.
- [apps_script/Code.gs](apps_script/Code.gs): the Gmail to Drive script.
