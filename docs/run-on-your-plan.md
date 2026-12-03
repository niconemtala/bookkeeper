# Running it on a Claude plan, with no API key

The `claude-code` provider reads each PDF through Claude Code in headless mode (`claude -p`), so the reading runs on a Claude subscription instead of API credit. Everything else stays the same: the same checks, ladder, rules, storage and index.

```bash
ARCHIVIST_PROVIDER=claude-code python3 archivist.py run
```

Each read runs Claude Code with only its Read tool, no MCP servers and no saved session, and requires an answer in the record's JSON schema (`--json-schema`). The code does the filing.

## On a schedule

The simplest way is a Claude Code scheduled task that runs that command each morning in a checkout of this repo. The prompt can be one line:

> Run `ARCHIVIST_PROVIDER=claude-code python3 archivist.py --config archivist.production.json sync-index pull`, then `run`, then `sync-index push`. Tell me what was parked and why.

A cron job on any machine that has `claude` signed in works the same way.

## Trade-offs

- It needs a machine with Claude Code signed in, and the plan's usage limits apply. GitHub Actions with an API key needs neither.
- Claude Code adds its own prompt to every call, about 14,000 tokens, mostly cached. The cost figures in the eval come from these runs, so they overstate what a direct API call would cost.
- Files still go to OneDrive through Microsoft Graph, so unlike v1 the machine doesn't need the folder synced.
