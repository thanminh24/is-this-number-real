# Tests for the agents

Two parts with separate scores. The reasons are in the
[design](../docs/design.md).

| Part | Question | Development | Locked |
|---|---|---|---|
| Change cases | "Why did this number change?" | 24 | 48 |
| Payment questions | "What are the total fees for this shop in March?" | 20 | 60 |

## Make them

Load the [Iowa example](../examples/iowa/README.md) first.

```bash
uv run python -m evals.changes.make development    # then: locked
uv run python -m evals.dabstep.download
uv run python -m evals.dabstep.questions development    # then: locked
uv run python -m evals.run changes fixed-rules my-rules --times 1
```

The same code and data always give the same cases. They are saved in `data/`,
which git ignores. The final versions are frozen: `sha256sum -c
evals/frozen-sets.sha256` must pass.

## Run an agent

Every run is saved in `runs/`. Start the same label again to continue.

```bash
uv run python -m examples.payments.load
uv run python -m evals.run changes single my-label
uv run python -m evals.run payments single my-label
```

## Rules every system gets

- [Answer rules](../src/capstone/agents/answer-rules.md) for the change cases.
- [Written fee rules](dabstep/fee-rules.md) for the payment questions.

## What keeps the test fair

- Development and locked sets share no kind of cause, question shape, county,
  supplier or category. They also share no statewide week.
- Each case has its own two logins. They cannot read other cases or the original
  data.
- True notes that explain nothing, and small gaps in the load records, appear in
  the cases on purpose.
- Every payment answer is worked out twice, in Python and in SQL. Both agree on
  all 80.

## Scores on the 24 development change cases, 2026-12-30

| System | Right verdict | Right cause | False alarms |
|---|---|---|---|
| Always "not enough evidence" | 25% | 25% | 0% |
| Fixed rules, no model | 58% | 54% | 17% |
