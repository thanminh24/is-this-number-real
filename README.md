# Capstone (working title)

**Status: starter only.** The server and page run. There is no agent yet, and no
results to show. The problem is a proposal: see the [brief](docs/brief.md).

## Run it

```bash
uv sync
npm --prefix web ci
npm --prefix web run build
uv run --env-file .env run-api      # http://127.0.0.1:8010
```

To work on the page with live reload, keep the server running and use
`npm --prefix web run dev`.

## Check it

```bash
uv run ruff check .
uv run pytest -q -m "not live"
npm --prefix web run build
```

## Read next

| File | What it answers |
|---|---|
| [docs/brief.md](docs/brief.md) | What problem, for whom, and what already exists |
| [docs/parts-to-take.md](docs/parts-to-take.md) | What could come from the two earlier agents |
| [docs/ui-style.md](docs/ui-style.md) | How the page should look |

Keys live in `.env`, which git ignores. The names the starter uses are in
`.env.example`.
