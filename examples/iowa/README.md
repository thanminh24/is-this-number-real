# Example company: Iowa state warehouse

Real sales from the state's alcohol warehouse to licensed stores, 2024 and 2025.
Source: State of Iowa, *Iowa Liquor Sales*, [2024](https://catalog.data.gov/dataset/iowa-liquor-sales-2024)
and [2025](https://catalog.data.gov/dataset/iowa-liquor-sales-2025), listed as
CC BY 4.0. Load records are made up.

## Run it

```bash
docker compose up -d --wait
uv run python -m examples.iowa.download   # about 1.1 GB
uv run python -m examples.iowa.load       # replaces the "iowa" tables
DATABASE_URL=postgresql://checker:local-only@127.0.0.1:5440/company \
  uv run python -m capstone.connect examples/iowa/company.toml
```

The last command prints `Ready`.

| Login | Can read |
|---|---|
| `analyst` | Sales |
| `checker` | Sales and load records |

Both logins are read-only. The password is for this local database only.

## Checked on 2026-12-30

| | |
|---|---|
| Rows | 5,081,595, the same as in the raw files |
| Stores, products, suppliers | 2,353 / 6,464 / 274 |
| Typical weekly change in sales | 8.0%. A quarter of weeks change by 14.9% or more |
| Middle 80% of weekly changes | From -15.5% to +16.7% |

**Watch out:** `invoice_id` changes meaning on 1 September 2025. Before, each
product line had its own ID. After, all lines on one bill share it. Counting
different IDs would show a fall of about 95% that never happened.
