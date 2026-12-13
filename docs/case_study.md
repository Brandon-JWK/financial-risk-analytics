# Financial Risk & Scenario Analytics case study

## Problem and approach

Scenario dashboards can hide errors when model assumptions, database grain and reporting measures are unclear. This project makes the workflow traceable. A company-month has typed financial inputs and explicit units. A scenario applies a specified revenue change and annual rate shock. Python and PostgreSQL calculate each outcome separately and must agree before the dataset is used for BI.

The demo uses 36 fictional company-months and four scenarios. The two BI artifacts and offline browser demo use one reconciled snapshot. A separate grid evaluates 30 combinations of revenue and rate shocks.

The release contains the browser dashboard, Tableau workbook and Power BI project. Start in the browser to compare presets, inspect a month or try a custom shock. [GitHub release](https://github.com/Brandon-JWK/financial-risk-analytics/releases/latest)

## What the seed-42 demo showed

| Scenario | Pre-tax profit across 36 company-months | Change from baseline |
|---|---:|---:|
| Baseline | S$588,265.64 | S$0.00 |
| Revenue decline of 10% | S$169,049.24 | −S$419,216.40 |
| Rate increase of 200 bp | S$580,636.76 | −S$7,628.88 |
| Combined shock | S$161,420.36 | −S$426,845.28 |

In this synthetic run, the revenue shock has the larger impact. Operating costs stay fixed, so each dollar of lower revenue passes through to pre-tax profit. The rate shock acts only through monthly interest on the modelled debt. The independently applied shocks add to the combined change after cent-level rounding.

## Evidence and limitations

- The seed-42 Python and PostgreSQL exports matched byte for byte. The same import reuses its run hash, preserving 144 result rows.
- The v1.6.0 browser dashboard was tested offline at five widths from 320 to 1440 pixels. The checks covered keyboard and touch controls, reduced motion, exact monthly results, custom shocks and the filtered CSV. [Browser dashboard](evidence/demo.png) · [Mobile shock explorer](evidence/shock-explorer-mobile.png)
- The Power BI model in v1.6.0 is identical to the previously verified model. Its earlier Desktop check matched PostgreSQL counts, profits, revenue and interest effects, and loss periods for all four scenarios. [Earlier Power BI screenshot](evidence/power-bi.png)
- Tableau packages the reconciled PostgreSQL CSV. In the earlier Desktop check, company, month and scenario filters updated all three charts. Fictional A’s June 2025 combined scenario showed a pre-tax loss of S$6,311.61, matching the SQL export. [Earlier Tableau screenshot](evidence/tableau.png)
- Tests verify the hand-worked S$19,400 baseline and S$9,200 combined case, zero-shock equality, duplicate and missing inputs, exact rounding, rollbacks and the BI snapshot.
- The model assumes immediate repricing and static costs and debt within a scenario. It excludes taxes, maturity schedules, working capital, balance-sheet feedback and seasonality. The synthetic generator makes no claim about real companies or future outcomes.
- The CPI context shows the published All Items index with 2024 as the base year. The 2025 extract was verified again on 10 December 2026 against data.gov.sg under the Singapore Open Data Licence. [Singapore Department of Statistics dataset](https://data.gov.sg/datasets/d_bdaff844e3ef89d39fceb962ff8f0791/view) · [Singapore Open Data Licence](https://data.gov.sg/open-data-licence)

## Portfolio discussion

For CSD, demonstrate the input contract, the SQL keys, and the transaction that keeps a failed reconciliation from committing. For DAI, compare the baseline and combined lines, then filter to one company-month and use the shock explorer to see how changing revenue or interest affects profit. Use the hand-worked case before discussing the aggregate.

The implementation was built with Codex assistance. This is an independent educational project with synthetic company financials and a separately attributed public CPI series.
