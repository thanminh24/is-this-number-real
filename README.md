# Is this number real?

Ask why a number changed in your company's data, and a team of AI agents looks for the cause. One agent queries the data, one checks whether the data itself is broken, and one reads the company's notes. A lead agent gives the answer, and each claim must name the query result or note behind it. The same chat also answers plain data questions, with charts.

![A lead agent asks three helpers, and every claim must name its proof. The team raises far fewer false alarms than one agent](figures/overview.png)

By [Than Tue Minh](https://thanminh24.github.io).

| Verdict | Meaning |
|---|---|
| Business | Something real happened, such as a store closing |
| Data | The number is wrong, such as a day loaded twice |
| Normal variation | It moves this much in ordinary weeks |
| Not enough evidence | Nothing proves the cause |

## 1. Install

You need Docker, [uv](https://docs.astral.sh/uv/) and Node.

```bash
git clone https://github.com/thanminh24/is-this-number-real.git
cd is-this-number-real
docker compose up -d --wait
npm --prefix frontend ci
npm --prefix frontend run build
```

Get a free model key at [build.nvidia.com](https://build.nvidia.com) and put it in a local settings file at the top of the repo. `.env.example` shows the name. Without a key you can still replay the saved examples.

## 2. Dataset

```bash
cd backend
uv run python -m companies.iowa.download      # about 1.1 GB
uv run python -m companies.iowa.load
```

- State of Iowa, *Iowa Liquor Sales*, [2024](https://catalog.data.gov/dataset/iowa-liquor-sales-2024) and [2025](https://catalog.data.gov/dataset/iowa-liquor-sales-2025), 5,081,595 order lines. Listed as CC BY 4.0. Store and supplier names are replaced by numbers, because the test notes invent events. The load records are made up.
- Adyen, [*DABstep*](https://huggingface.co/datasets/adyen/DABstep), card payments and fee rules. CC BY 4.0. The questions here are our own, so the results are not DABstep scores.

## 3. Run

```bash
uv run run-api                                # http://127.0.0.1:8010
```

![An answer, with the team that found it](figures/answer.png)

- **Ask why** sends a week to the agents. **Data overview** draws a first look at the data without a model.
- **Add files** takes CSV or Excel up to 50 MB, and notes as text, Markdown or PDF.
- The server has no login and answers only on this computer. Tables stay in the local database, but the query results and notes that the agents read are sent to NVIDIA.

| Option | Meaning | Default |
|---|---|---|
| `AGENT_ENGINE=langgraph` | Run the agents on [LangGraph](https://github.com/langchain-ai/langgraph), with the same tools, limits and proof checks | our own plain loop |
| `COMPANY_FILE` | Settings file of your own company | the example companies |
| `ANALYST_DATABASE_URL`, `CHECKER_DATABASE_URL` | Read-only logins to your own database. The checker login also reads the load records | the local database |

To use your own PostgreSQL database, draft its settings file, correct each `CHECK`, and run the command again until it prints `Ready`. Then start the page with the last three options above.

```bash
DATABASE_URL=... uv run python -m app.company.connect my-company.toml
```

## 4. Results

Scores on locked questions that were never used to improve the agents, 3 tries each:

| System | "Why did it change?", right | False alarms | Payment questions, right |
|---|---|---|---|
| Fixed rules, no model | 65% | 8% | not run |
| Single agent | **74%** | 36% | 47% |
| Single agent, rules read first | not run | not run | **62%** |
| Team | **74%** | 8% | 59% |

The team is not better overall. It is right as often as the single agent, with far fewer false alarms and about three times the waiting time. All tables, limits and commands to repeat the tests: [tests and full results](backend/evals/README.md).

## 5. Code layout

```text
backend/app/         agents, agent loop, company data, overview and server
backend/companies/   the two example companies
backend/evals/       questions, scoring and comparison
backend/tests/       code checks: uv run pytest -q -m "not live"
frontend/            the web page
```

## Known limits

- On the practice questions the team had 92%. The locked score is the honest one.
- Every system is weak on exact sums of fees.
- The causes in the change cases are planted, so they are cleaner than real life.
- The agents have read-only logins. A filter cuts orders to the AI out of notes and tables, but only those it recognises: with it, the chat followed 0 of 24 hidden orders in known wordings and 5 of 23 in new ones. Treat notes from strangers with care.

## License

[MIT](LICENSE) for the code. The data keeps the licenses named above.
