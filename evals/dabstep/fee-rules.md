# Written rules for the payment questions

The manual leaves some points open. Every system gets these rules, so all of
them answer the same question.

| Point | Rule |
|---|---|
| Fraud level | Money of payments with a fraudulent dispute, divided by all money, for one merchant in one calendar month |
| Monthly volume | All money of one merchant in one calendar month, refused payments included |
| Range limits | Both ends of a range belong to it. `<` and `>` leave the limit out |
| Empty rule field | `null` and an empty list both mean "fits every value" |
| Capture delay | The merchant's number of days must fit the rule's range. `immediate` and `manual` fit only the same word |
| Domestic payment | The issuing country is the same as the acquirer country |
| Several rules fit one payment | Every one of them is charged. Add the fees |
| No rule fits a payment | That payment has no fee |
| Average fee of a card scheme | The plain average over the rules that fit the question. Fields the question does not mention are ignored |
| Merchant category names | Use `merchant_category_codes.csv`, not the examples in the manual |
| Rounding | Round only the final answer, to the number of decimals asked for |
