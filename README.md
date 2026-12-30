# Capstone (working title)

**Status: being tested.** One agent, a team of agents and the web page run. The
scores are not final. See the [design](docs/design.md).

## Run it

```bash
uv sync
npm --prefix web ci
npm --prefix web run build
uv run --env-file .env run-api      # http://127.0.0.1:8010
```

Live questions use the [Iowa example](examples/iowa/README.md) unless you name
your own company with `COMPANY_FILE`, `ANALYST_DATABASE_URL` and
`CHECKER_DATABASE_URL`. Both logins must be read-only.

| Page | What it does |
|---|---|
| Examples | Replays saved runs. Needs no key and no database |
| Ask | Runs the agents on a new question |
| Scores | Compares the systems |
| Review | Shows failed test runs, and saves a note on what went wrong |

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
| [docs/design.md](docs/design.md) | What we build, how we measure it, and in which order |
| [examples/iowa](examples/iowa/README.md) | How to load the example company |
| [evals](evals/README.md) | The test cases and the first scores |
| [docs/brief.md](docs/brief.md) | The first idea. The design replaces it |
| [docs/parts-to-take.md](docs/parts-to-take.md) | What could come from the two earlier agents |
| [docs/ui-style.md](docs/ui-style.md) | How the page should look |

Keys live in `.env`, which git ignores. The names are in
`.env.example`.
