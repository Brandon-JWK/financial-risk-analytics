# CSV data dictionary

The generator creates three fictional companies and 12 monthly observations per company from January to December 2025. The year is a label for the synthetic sequence. A local random-number generator seeded from the CLI chooses monthly revenues between S$80,000 and S$160,000, costs of 73% to 97% of revenue, debt between S$60,000 and S$200,000 and annual borrowing rates between 400 and 750 basis points. Each month is drawn independently.

## financials.csv

The primary key is `(company_id, month)`. The UTF-8 CSV uses one header row and expects every field on every data row. An input file may reorder the columns. Money uses SGD in whole cents and is exported to two decimal places.

| Column | Type and meaning |
|---|---|
| `company_id` | Fictional identifier, 1–40 uppercase letters, digits or underscores, starting with a letter |
| `month` | First day of the observation month in `YYYY-MM-DD` format |
| `revenue_sgd` | Revenue for that month |
| `operating_cost_sgd` | Operating cost for that month, excluding interest |
| `debt_sgd` | Debt balance used to calculate interest for the month |
| `annual_rate_bps` | Annual borrowing rate in whole basis points, from 0 through 10,000 |

Input monetary values range from S$0 to S$999,999,999,999.99. The fixed scenarios must leave the annual rate within 0–10,000 basis points for every input row. For example, a baseline over 9,800 bp cannot run the +200 bp scenario and the command will report the affected company-month.

## scenario_results.csv

The result key is `(company_id, month, scenario_id)`. The output includes all input columns and the following fields.

| Column | Meaning |
|---|---|
| `scenario_id` | `baseline`, `revenue_decline`, `rate_increase` or `combined` |
| `revenue_change_pct` | Relative change in revenue, expressed in percent. A value of −10 means a 10% decrease. |
| `annual_rate_shock_bps` | Signed change to the annual rate in basis points |
| `scenario_revenue_sgd` | Revenue after applying the scenario |
| `scenario_annual_rate_bps` | Borrowing rate after applying the scenario |
| `baseline_interest_expense_sgd`, `scenario_interest_expense_sgd` | Monthly interest before and after the shock |
| `baseline_pre_tax_profit_sgd`, `scenario_pre_tax_profit_sgd` | Monthly pre-tax profit before and after the shock |
| `profit_delta_sgd` | Scenario pre-tax profit less baseline pre-tax profit, with negative values indicating a decrease |

Filter or group by scenario before aggregating baseline metrics, which repeat once per scenario for the same company-month. Compare debt balances at a point in time. Summing them across months would count repeated snapshots.

## Other exports

| File | Row grain and contents |
|---|---|
| `preview/scenario_totals.csv` | One row per preset. `company_months` counts observations. The three SGD columns sum baseline profit, scenario profit and profit change for that preset. |
| `sensitivity.csv` | One row per revenue and annual-rate shock pair. Includes the observation count, baseline and scenario profit, profit change, and the number of company-months with scenario profit below zero. The default grid has 30 pairs. |
| `singapore-cpi-2025.csv` | One observed All Items CPI value per month. `cpi_index_2024_base` uses 2024 = 100 and `source_dataset` identifies the data.gov.sg dataset. This optional series is displayed as historical context. |
| Browser filtered CSV | One row per selected company-month for the selected preset. `scenario` is the preset ID. `revenue_effect_sgd` is shocked revenue less baseline revenue. `interest_effect_sgd` is baseline interest less shocked interest. The two effects sum to `profit_change_sgd`. |
