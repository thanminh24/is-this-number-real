# Answer rules

Every system gets these rules, so no system has to guess them.

## Verdict

| Verdict | Use it when |
|---|---|
| `normal` | The change is within the usual range |
| `business` | The change is outside the range, and a note or the data shows the real event behind it |
| `data` | The change is outside the range because rows or amounts are wrong, and a record, a note or the data shows it |
| `not_enough_evidence` | The change cannot be measured, or nothing shows why it happened, or the evidence points to more than one cause |

- **Usual range:** take the weekly changes, in percent, of all earlier weeks shown. The range
  runs from the 10th to the 90th percentile.
- A week runs from Monday to Sunday. The change compares the week in question
  with the week before.
- **A cause must be large enough to explain the change, and must concern the part
  of the company in the question.** Losing a few rows in a load is common.
- A guess, a rumour or a plan is not proof.
- A day with far too few rows is a data fault only if its load record or a note
  shows it. When that day has no load record at all, nothing shows whether the
  load was complete, so the verdict is `not_enough_evidence`.
- Rows that are stored twice are proof in themselves.
- A store that stops ordering is a real event only if something shows why it
  stopped.

## Cause

| Cause | Meaning |
|---|---|
| `customer_stopped` | One store stopped buying |
| `price_change` | Prices changed |
| `out_of_stock` | A product was not available |
| `promotion_ended` | A special offer ended |
| `local_event` | Something in one area closed many stores |
| `delivery_problem` | Orders could not be delivered |
| `incomplete_load` | Part of a day was not loaded |
| `repeated_load` | A day is in the data more than once |
| `late_load` | One or more whole days are not loaded yet |
| `missing_group` | One whole county, supplier or category is missing |
| `wrong_currency` | Amounts are in the wrong currency |
| `returns_error` | Returns were counted as sales |
| `none` | Use with `normal` |
| `unknown` | Use with `not_enough_evidence` |
