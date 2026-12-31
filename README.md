# Is this number real?

Ask anything about your company's data in a chat. When you ask why a number
changed, AI agents look for the cause, prove each claim with a real query or
document, and say so when the proof is missing.

**Status: tested on the practice questions.** The locked questions are still
closed, so these scores are not final.

| You ask | Who answers |
|---|---|
| Why did this number change? | The team of agents. You get one of the verdicts below |
| An overview, a trend, a total, a list | One agent, with a chart when it helps |
| A value that depends on your written rules, such as a fee | The team, after the researcher has read the rules in your documents |
| Show me the query | The program shows the saved queries of the last answer |

A front desk agent reads each message and picks who answers. Only the tests use
one fixed system, which you name in the command, so that scores can be compared.

| Verdict | Meaning |
|---|---|
| Business | Something real happened, such as a store closing |
| Data | The number is wrong, such as a day loaded twice |
| Normal variation | It moves this much in ordinary weeks |
| Not enough evidence | Nothing proves the cause |

## Folders

```
backend/
  app/
    agents/      one file per agent: front_desk, single, lead,
                 data_analyst, data_checker, researcher
    core/        what all agents share: loop, tools, evidence, reports, model
    company/     the company's database and settings file
    server/      live questions, saved runs, and the web page
  companies/     two examples: iowa (sales) and payments
  evals/         test cases, scoring and comparison
  tests/         quick code checks
  replays/       saved runs that the page can replay
frontend/        the web page
data/, runs/     downloads and test results, not in git
```

## Run it

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node. Put your NVIDIA key in
a local settings file at the top of the repo; `.env.example` shows the name.

```bash
docker compose up -d --wait
npm --prefix frontend ci
npm --prefix frontend run build
cd backend
uv run python -m companies.iowa.download   # about 1.1 GB
uv run python -m companies.iowa.load
uv run run-api                             # http://127.0.0.1:8010
```

The example cases on the page are saved practice runs of the team, one for each
verdict, chosen because the answer is right. Replaying them needs no key and no
database. To use another NVIDIA model, start the server with `NVIDIA_MODEL=` and
its name.

The server has no login. It answers only on this computer, and refuses requests
that other websites send. The page shows only what a customer needs.
`uv run run-api --with-tests` adds the scores and the failed test runs.

## Use your own data

On the page, press **Add files** and choose a CSV or Excel file. Say which
column is the date and which is the amount. Then add notes about your company,
as text, Markdown or PDF, if you have any. The first sheet of an Excel file is
used, and a file can be up to 50 MB.

The tables stay in your local database, each with its own read-only login. The
query results and notes that the agents read are sent to NVIDIA's model.

### Or connect your database

You need PostgreSQL and read-only logins. Run these in `backend/`:

```bash
DATABASE_URL=... uv run python -m app.company.connect my-company.toml
```

The first run drafts the file. Correct each `CHECK`, then run it again until it
prints `Ready`. Start the server with `COMPANY_FILE`, `ANALYST_DATABASE_URL` and
`CHECKER_DATABASE_URL`. The checker login also reads the load records.

## Test the agents

Two parts, with separate scores. Run everything in `backend/`.

| Part | Question | Practice | Locked |
|---|---|---|---|
| Change cases | "Why did this number change?" | 24 | 48 |
| Payment questions | "What are the total fees for this shop in March?" | 20 | 60 |

```bash
uv run python -m evals.changes.make development      # then: locked
uv run python -m evals.payments.download
uv run python -m evals.payments.questions development    # then: locked
uv run python -m companies.payments.load

uv run python -m evals.run changes fixed-rules my-rules --times 1
uv run python -m evals.run changes single my-label   # or: team; or: payments
uv run python -m evals.compare changes my-label other-label
```

Start the same label again to continue a run that stopped. The question sets are
frozen: `sha256sum -c backend/evals/frozen-sets.sha256`, run at the top of the
repo, must pass.

**The claim judge** is a model that decides whether the results that a claim
names really support it. It is tested on claims from the saved runs of the change
cases. It does not take part in the answers yet.

```bash
uv run python -m evals.claims.run practice my-judge    # also claims made wrong on purpose
uv run python -m evals.claims.run test my-judge        # claims from other cases
uv run python -m evals.claims.marks choose my-judge    # then mark them on the page
uv run python -m evals.claims.marks compare my-judge   # person against judge
```

To mark, start the server with `--with-tests` and open **Mark claims**. The page
does not show what the judge decided.

**What keeps the test fair**

- Every system gets the same [answer rules](backend/app/core/answer-rules.md) and
  [fee rules](backend/evals/payments/fee-rules.md).
- Practice and locked sets share no kind of cause, question, county, supplier or
  category. The locked set is run once, at the end.
- Each case has its own logins, which cannot read other cases or the original
  data.
- Some notes are true but explain nothing, and small loading gaps are normal.
- Every payment answer is worked out twice, in Python and in SQL.

**Scores on the practice questions, 2026-12-31**

The agents were improved on these questions, mostly the team, so expect lower
scores on the locked ones. Model: `nvidia/nemotron-3-ultra-550b-a55b`, 3 tries
for each question, a limit of 400,000 tokens for each try.

| Change cases (24) | Right verdict | False alarms | Right every time | Tokens |
|---|---|---|---|---|
| Always "not enough evidence" | 25% | 0% | 25% | none |
| Fixed rules, no model | 58% | 17% | 58% | none |
| Single agent | 85% | 25% | 75% | 193k |
| Team | **92%** | 3% | **79%** | 216k |

| Payment questions (20) | Right answer | Right every time | Tokens |
|---|---|---|---|
| Always zero | 0% | 0% | none |
| Single agent | 32% | 25% | 53k |
| Single agent, rules read first | 60% | 40% | 105k |
| Team | **70%** | **50%** | 110k |

- **What helps most on payments is reading the rules first**, a step fixed in
  code. It explains 17 of the 23 extra right answers of the team. The rest is
  too small to be sure of.
- The difference in right verdicts, 92% against 85%, is also too small to be
  sure of. The single agent's false alarms come mostly from one kind of case, a
  store that stops without a note.

`uv run python -m evals.scores_page` writes the page of scores from the saved
runs.

## Check the code

```bash
npm --prefix frontend run build
cd backend
uv run ruff check .
uv run pytest -q -m "not live"
```

## The data

- **Iowa:** State of Iowa, *Iowa Liquor Sales*,
  [2024](https://catalog.data.gov/dataset/iowa-liquor-sales-2024) and
  [2025](https://catalog.data.gov/dataset/iowa-liquor-sales-2025), listed as
  CC BY 4.0. 5,081,595 real rows. Store and supplier names are replaced by
  numbers, because the test notes invent events. Load records are made up.
- **A trap in it:** `invoice_id` changes meaning on 1 September 2025. Before,
  each product line had its own ID; after, a whole bill shares one. Counting
  IDs shows a fall of about 95% that never happened.
- **Payments:** Adyen,
  [DABstep](https://huggingface.co/datasets/adyen/DABstep), CC BY 4.0. We ask our
  own questions, so our results are not DABstep scores.
