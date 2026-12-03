# Archivist

![eval](https://github.com/niconemtala/archivist/actions/workflows/ci.yml/badge.svg)

Every document that arrives by email gets read, checked, named and filed in the right folder, with nobody's laptop switched on. That means PDFs, photos of receipts, Word, Excel and PowerPoint files, and receipts that are the email itself, with no attachment. Anything it can't read is parked for a person, never dropped. When the reconciliation agent finds a bank line with no paperwork behind it, it asks the archivist, which looks the document up in its index.

This is version 2. Version 1 ran as a Claude skill on my Mac: a Google Apps Script saved email PDFs to Drive, and each morning Claude read them and filed them into SharePoint through the OneDrive folder synced to my laptop. It worked, but it only ran when the laptop was on, and the model did everything, including moving files. Once, a PDF got corrupted on its way through the model's context. It also only took PDFs, while invoices, expense claims and contracts also arrive as photos and Office files. Version 2 keeps the Apps Script, widens what it saves, and moves everything else to code.

All documents here are invented. The company is Fernhill Analytics, and its vendors match the bank lines in [recon-agent](https://github.com/niconemtala/recon-agent).

## How it works

```mermaid
flowchart LR
    A[Gmail] -->|Apps Script, every 10 min| B[Drive: Email PDFs/YYYY-MM]
    B -->|repository_dispatch| C[GitHub Actions run]
    C --> D{Same bytes<br>already filed?}
    D -->|yes| X[Duplicate, no read]
    D -->|no| U{A format<br>it can read?}
    U -->|HEIC, zip, old .doc| P
    U -->|PDF, photo, Word,<br>Excel, PowerPoint| E[Read: Haiku]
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

The model does one thing: it reads the document and returns a record with a fixed JSON schema (type, party, date, reference, currency, subtotal, tax, adjustments, total, signed, summary). It never moves a file or picks a folder. Code does the rest:

- **Checks.** The total, reference and party must be printed in the document's text, and the total must sit on a line that calls it a total, amount due, paid or similar, not on the VAT row. Subtotal plus tax plus adjustments must equal the total. An invoice needs a total and a reference. A contract or board pack carries no amount for the books, whatever figures it quotes, so code clears them. If the document names a vendor we know but the record names one we don't, the model probably took the reseller for the vendor.
- **The ladder.** Haiku reads first. If its record fails a check, Sonnet reads it, then Opus. If none pass, the document is parked with the reasons. A cheap model can go first because it doesn't have to be trusted, only checked.
- **Scans and photos.** These have no text to check against, so a reading only counts when two models pass the checks and agree.
- **Duplicates.** Identical bytes are caught before any read, so they cost nothing. A reminder copy of the same bill (same party, type, reference and amount) is caught after the read.
- **Rules.** `rules.csv` maps document types to folders and `vendors.csv` maps vendors to categories. A new vendor is parked, not guessed. When a person files it, `archivist.py correct` adds a row, so the next one files itself.
- **Storage.** Files go to OneDrive or SharePoint through Microsoft Graph. Every upload is read back and compared by SHA-256. Nothing is overwritten or deleted.
- **Index.** SQLite, kept next to the files in OneDrive between runs. An MCP server exposes `find_document`, `get_document` and `list_parked`.

## What it takes in

| Arrives as | How it's read | What the checks compare against |
|---|---|---|
| PDF | Sent to the model as a PDF | The PDF's text layer |
| Scanned PDF, JPG, PNG | Sent as a PDF or an image | Nothing: two models must agree |
| Word (.docx) | Its text, paragraphs and tables | The same text |
| Excel (.xlsx) | Every sheet, row by row, with date cells shown as dates | The same text |
| PowerPoint (.pptx) | Every slide, then the speaker notes | The same text |
| A receipt email with no attachment (.eml) | Sender, date, subject and body, with HTML tables kept row by row | The same text |
| Anything else (HEIC, zip, old .doc and .xls, Pages) | Not read | Parked with a note to save it as PDF |

The Apps Script saves an email as a .eml file when its subject looks like a receipt, order or invoice and it has no attachment: taxi rides, online orders, app stores. Marketing that slips through is read, called "other" and skipped. The filed copy is always the original file, renamed. Calendar invites, contact cards and small signature logos are skipped by the Apps Script before they reach Drive. A bigger logo that gets through is read, called "other" and skipped.

## Results

`python3 eval.py` files the 52 files in the mock inbox (42 PDFs, a photo, two Word files, an Excel claim, a PowerPoint board pack, three emails with no attachment, a signature logo and an iPhone HEIC) against an answer key, and fails CI if anything regresses. It replays recorded readings from real model runs, so it is free and gives the same answer every time. [Full results](eval/results.md).

| Setup | Right outcome | Wrong filings | Cost per document |
|---|---|---|---|
| Haiku only | 45/52 | 0 | $0.0009 |
| Sonnet only | 46/52 | 0 | $0.0157 |
| Opus only | 46/52 | 0 | $0.0317 |
| **Ladder: Haiku → Sonnet → Opus** | **52/52** | **0** | **$0.0033** |

The single-model setups park the five photos and scans, because one model has no second reading to agree with. Haiku also parks the draft contract: it gave a reference that isn't printed on the document, so the check rejected it. On the ladder, those go up to Sonnet and the whole inbox files correctly for about a tenth of the cost of Opus alone. Costs are from Claude Code's headless runs and include its own prompt overhead, so a direct API call costs less.

The Office files are where the models slipped. Haiku booked the draft contract's £20,000 fee table as its total, and all three gave the board pack a currency because its slides quote revenue in pounds. Neither reaches the index, because code clears money fields on papers that aren't bills.

Most documents read cleanly, which means the eval alone doesn't show the checks working. So it also plants mistakes in Haiku's reading and checks what happens:

| Planted mistake | Result |
|---|---|
| A total that isn't on the document | caught |
| The total before a credit was applied | caught |
| An invoice number off by two digits | caught |
| The reseller taken for the vendor | caught |
| No total at all | caught |
| A wrong amount read off a photo | caught |
| Excel: digits swapped in the claim total | caught |
| Word: the VAT line read as the total | caught |
| Currency taken from a guide price in another currency | caught |
| Day and month swapped | slips through |
| A receipt called an invoice | slips through |

The last two are known gaps. A swapped date is still a real date, so it would need a check against the email's date. A receipt called an invoice files to the same folder under a different label, so it would need a stricter type check. CI fails if any of the first nine stops being caught.

### Other models: GPT and Gemini

The reader isn't tied to Claude. `record.py --provider openrouter` reads the same inbox with any model on OpenRouter, and `python3 compare.py` replays them alone and in ladders. [Full comparison](eval/model-comparison.md). The Claude rows here are direct API calls through the same route, so the costs compare like for like.

| Setup | Right outcome | Wrong filings | Cost per document |
|---|---|---|---|
| Claude: Haiku → Sonnet → Opus | 52/52 | 0 | $0.0013 |
| GPT: Luna → Sol → Astra | 52/52 | 0 | $0.0007 |
| Gemini: Flash-Lite → Hydrogen → Neon | 50/52 | **1** | $0.0023 |
| GPT Luna → Claude Haiku → Claude Sonnet | 52/52 | 0 | $0.0002 |

On their own, every model lands between 44 and 46 out of 52, the same as Claude, because no single model can file a scan. In a ladder, GPT does as well as Claude for about half the cost. Gemini's cheapest model read a US-style date on one invoice the wrong way round (5 November as 11 May), and because a swapped date is still a real date, the checks let it through and it filed under the wrong month. That is the known gap above, met for real. The cheapest setup that filed everything right was a mixed one: GPT's smallest model first, then Claude Haiku, then Claude Sonnet.

## Answering the reconciliation agent

`examples/recon_questions.py` starts the MCP server as a separate process and asks it about the ten bank lines recon-agent parked. It finds paperwork for nine of them ([answers](examples/recon_answers.md)). For example:

- **B030**, £126 "Transaction": invoice NF-0412 from Namefold, a quarterly domains plan. The card shows up on statements as "Transaction".
- **C012**, the same £126 back after 32 days. Recon's stored rule said Namefold billed quarterly, so it parked the line. Invoice NF-0466 shows the plan moved to monthly.
- **B027**, Relaywire INV-2207 paid twice: the invoice and the credit note refunding the second payment.
- **C014**, £19.80 sent to L. Varga: the Excel expense claim REIMB-5, for a train fare. Recon's register still says unpaid, so the register needs updating.

The tenth is a payroll run, which has no bill. The archivist says so and doesn't guess.

## Asking the reconciliation agent

The conversation runs both ways. Recon has its own MCP server (`recon_mcp.py` in recon-agent) with two tools, and the archivist asks it two things:

- **Has this bill been paid?** `python3 archivist.py payments` asks `find_payment` for every filed bill and marks it in the index: paid, paid twice, refunded, unpaid, or too new to check. Each status cites the bank line, and recon's decision on it.
- **What did the person already tell recon?** `python3 archivist.py learn-from-recon` reads recon's decision register. A vendor the person named there becomes a vendor rule here, and anything parked for want of it gets filed. It never overwrites a rule; if the two disagree, it says so.

On the mock data ([full run](examples/ask_recon.md)):

- 31 bills matched to the bank lines that paid them, and the Relaywire credit note matched to the refund.
- **Relaywire INV-2207 paid twice**, on 12 and 15 October. Both bank lines quote the invoice number.
- **Three unpaid invoices**, including the scanned Fairway invoice for £800, now 64 days old.
- **One card receipt with no bank line**: the Lunchbox photo from 12 November. Either the charge is missing from the feed or the receipt is someone's personal spend.
- **The Namefold invoices**, parked until the archivist learned the vendor from the answer given to recon ("It is Namefold, the domain registrar"), then filed.

```bash
export RECON_MCP="python3 ../recon-agent/recon_mcp.py"
python3 archivist.py payments
python3 archivist.py learn-from-recon
```

## Run it

```bash
python3 -m unittest discover tests      # 41 tests, no network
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

Regenerate the mock inbox with `python3 mock/make_docs.py` (needs Pillow, for the photos). The Word, Excel and PowerPoint files are written by `mock/ooxml.py` with the standard library.
