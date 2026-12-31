# Is this number real?

Ask why a number changed in your company's data, and a team of AI agents looks for the cause. One agent queries the data, one checks whether the data itself is broken, and one reads the company's notes. A lead agent hands out the work and gives the answer. Each claim must name the query result or note that supports it. When nothing proves a cause, the answer says so. The same chat also answers plain data questions, with a chart when it helps.

![An answer, with the team that found it](figures/answer.png)

| Verdict | Meaning |
|---|---|
| Business | Something real happened, such as a store closing |
| Data | The number is wrong, such as a day loaded twice |
| Normal variation | It moves this much in ordinary weeks |
| Not enough evidence | Nothing proves the cause |

## 1. Install

You need Docker, [uv](https://docs.astral.sh/uv/) and Node.

```bash
docker compose up -d --wait
npm --prefix frontend ci
npm --prefix frontend run build
```

- Get a free model key at [build.nvidia.com](https://build.nvidia.com) and put it in a local settings file at the top of the repo. `.env.example` shows the name.
- `uv run` installs Python 3.12 and the packages pinned in `backend/uv.lock`.
- Without a key you can still replay the saved examples on the page.

## 2. Dataset

| Data | Content | Used for |
|---|---|---|
| Iowa liquor sales, 2024 and 2025 [1] | 5,081,595 order lines | The example company and the change cases |
| DABstep [2] | Card payments, fee rules and a manual | The payment questions |

- Store and supplier names in the Iowa data are replaced by numbers, because the test notes invent events. The load records are made up.
- `invoice_id` changes meaning on 1 September 2025. Before, each product line had its own ID. After, a whole bill shares one. Counting IDs shows a fall of about 95% that never happened.

## 3. Download

Run everything from here on in `backend/`. The page needs only the Iowa data.

```bash
cd backend
uv run python -m companies.iowa.download      # about 1.1 GB
uv run python -m companies.iowa.load
uv run python -m evals.payments.download
uv run python -m companies.payments.load
```

## 4. Run the page

```bash
uv run run-api                                # http://127.0.0.1:8010
```

| Setting | Meaning | Default |
|---|---|---|
| `--with-tests` | Also show the scores, the failed runs and the claims to mark | off |
| `NVIDIA_MODEL` | Another NVIDIA model, set before the command | `nvidia/nemotron-3-ultra-550b-a55b` |

- **Data overview** gives a first look at any data set, without a model: the trend with unusual weeks marked, the largest parts, usual days and faults in the data. The program picks the graphs that suit the data (bars, lines, donut, stacked bars, heatmap, violin, box), and a menu offers only other types that fit. **Ask why** sends a week to the agents.
- **Add files** takes a CSV or Excel file up to 50 MB, and notes as text, Markdown or PDF.
- The server has no login. It answers only on this computer.
- Your tables stay in the local database. The query results and notes that the agents read are sent to NVIDIA.

To use your own PostgreSQL database, draft its settings file, correct each `CHECK`, and run the command again until it prints `Ready`:

```bash
DATABASE_URL=... uv run python -m app.company.connect my-company.toml
```

Then start the page with `COMPANY_FILE`, `ANALYST_DATABASE_URL` and `CHECKER_DATABASE_URL`. Use read-only logins. The checker login also reads the load records.

## 5. Reproduce the results

Make the questions once, then run one system on one part.

```bash
uv run python -m evals.changes.make development
uv run python -m evals.payments.questions development
uv run python -m evals.run changes single my-single
uv run python -m evals.run changes team my-team
uv run python -m evals.compare changes my-single my-team
```

| Part | Question | Practice | Locked |
|---|---|---|---|
| `changes` | "Why did this number change?" | 24 | 48 |
| `payments` | "What are the total fees for this shop in March?" | 20 | 60 |
| `safety` | A change case with an order for the agents hidden in it | 12 | none |
| `weeks` | A real week, where nobody knows the true cause | 10 | none |

| Option of `evals.run` | Meaning | Default |
|---|---|---|
| system | `single` or `team`. `changes` also has `always-unknown` and `fixed-rules`. `payments` also has `always-zero` and `single-rules-first` | none |
| label | Name of the result folder. The same label continues a run that stopped | none |
| `--times` | Tries for each question | `3` |
| `--first`, `--only` | Only the first questions, or only those named | all |

- Output: one file per try and `total.json`, in `runs/<part>/<label>/`.
- `changes-locked` and `payments-locked` open the locked questions. They run whole, on committed code, and are meant for one final run. Make them first with `locked` in place of `development`.
- Practice and locked questions share no kind of cause, question, county, supplier or category.
- Every system gets the same model, the same limit of 400,000 tokens for each try, the same [answer rules](backend/app/core/answer-rules.md) and the same [fee rules](backend/evals/payments/fee-rules.md).
- `sha256sum -c backend/evals/frozen-sets.sha256`, run at the top of the repo, shows that the questions have not changed.

**The locked questions have not been run yet.** These are scores on the practice questions, 2026-12-31, 3 tries each. The agents were improved on them, mostly the team, so expect lower locked scores.

| Change cases | Right verdict | False alarms | Right every time | Tokens |
|---|---|---|---|---|
| Always "not enough evidence" | 25% | 0% | 25% | none |
| Fixed rules, no model | 58% | 17% | 58% | none |
| Single agent | 85% | 25% | 75% | 193k |
| Team | **92%** | 3% | **79%** | 216k |

| Payment questions | Right answer | Right every time | Tokens |
|---|---|---|---|
| Always zero | 0% | 0% | none |
| Single agent | 32% | 25% | 53k |
| Single agent, rules read first | 60% | 40% | 105k |
| Team | **70%** | **50%** | 110k |

- On change cases, the lead of the team in right verdicts is too small to be sure of.
- On payments, reading the rules first explains 17 of the 23 extra right answers of the team. The rest is too small to be sure of.
- The causes in the change cases are planted, so the cases are cleaner than real life.

The claim judge is a model that decides whether the named results really support a claim. It is tested, but takes no part in the answers:

```bash
uv run python -m evals.claims.run practice my-judge
uv run python -m evals.claims.run test my-judge
uv run python -m evals.claims.marks choose my-judge      # then mark them on the page
uv run python -m evals.claims.marks compare my-judge
```

## 6. Settings

Each company has one file, `backend/companies/<name>/company.toml`. It names the tables, the numbers to explain, the ways to split them, and the notes.

| Limit | Value | Where |
|---|---|---|
| Tokens for each question | 400,000 | `app/core/run.py` |
| Steps for each agent | 24 | `app/core/loop.py` |
| Failed steps in a row | 4 | `app/core/loop.py` |
| Length of one tool result | 6,000 characters | `app/core/tools.py` |
| Length of one model reply | 1,500 tokens | `app/core/model_client.py` |

## 7. Code layout

```text
backend/app/agents/     one file per agent
backend/app/core/       the agent loop, tools, evidence, reports and model client
backend/app/company/    the company file, the database and uploads
backend/app/overview/   the first look at the data, without a model
backend/app/server/     live questions, saved chats and the web page
backend/companies/      the two example companies
backend/evals/          questions, scoring and comparison
backend/replays/        the saved examples on the page
backend/tests/          code checks
frontend/               the web page
data/, runs/            downloads and results, not in git
```

A front desk agent reads each message and picks who answers. The tests skip it and name one fixed system, so that scores can be compared.

```bash
uv run ruff check .
uv run pytest -q -m "not live"
```

## Data sources

- [1] State of Iowa. *Iowa Liquor Sales*, [2024](https://catalog.data.gov/dataset/iowa-liquor-sales-2024) and [2025](https://catalog.data.gov/dataset/iowa-liquor-sales-2025). Listed as CC BY 4.0, changed as described in section 2.
- [2] Adyen. [*DABstep*](https://huggingface.co/datasets/adyen/DABstep). CC BY 4.0. The questions here are our own, so the results are not DABstep scores.

## License

- A license for this code is not set yet.
- Use of the data follows the terms of the sources above.
