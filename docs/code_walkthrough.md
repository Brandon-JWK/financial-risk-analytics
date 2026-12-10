# Financial Risk & Scenario Analytics code walkthrough

## Start with one company-month

The project answers a focused question. If revenue or the borrowing rate changes while operating costs and debt stay fixed, how much does that change one month of pre-tax profit?

For setup commands and release downloads, see the project README. For the fields emitted by the calculator, sensitivity analysis and browser export, see the data dictionary. [README](../README.md) · [Data dictionary](data_dictionary.md)

Take a fictional company with S$100,000 in revenue, S$80,000 in operating costs and S$120,000 of debt at 600 basis points per year. Its baseline interest is S$600 for the month and its pre-tax profit is S$19,400. A combined shock takes 10% off revenue and adds 200 basis points to the annual borrowing rate. New revenue is S$90,000. Monthly interest rises to S$800. Subtracting costs and interest gives S$9,200 in pre-tax profit. The S$10,200 change can be explained as S$10,000 of lower revenue and S$200 of higher interest.

## Follow the data

```mermaid
flowchart LR
    A[Seeded fictional financials] --> B[CSV validation]
    B --> C[Python scenario calculation]
    B --> D[PostgreSQL inputs and scenarios]
    D --> E[SQL scenario results view]
    C --> F[Row-by-row comparison]
    E --> F
    F --> G[Reconciled CSV snapshot]
    G --> H[Tableau and Power BI]
    G --> I[Offline demo]
    B --> J[Sensitivity grid]
    K[Observed Singapore CPI] --> I
```

### 1. Generation and validation

`generate_data.py` uses a dedicated `Random` object, so the chosen seed controls the whole generated panel. It produces twelve 2025 months for each of three fictional companies. It samples monthly revenue and then chooses a fraction of that revenue as operating cost. Debt and annual rates are separate fields. This is a deliberate synthetic starting point with independently generated months. [Generator](../financial_risk/generate_data.py)

`csv_io.py` checks the CSV header, required fields, month format and company-month uniqueness. The frozen `FinancialRecord` class validates currency precision and bounds, date alignment and the annual rate. It is also used by the generator and the SQL export, so both routes go through the same financial input rules. A CSV error identifies its line and the offending field. [CSV reader](../financial_risk/csv_io.py) · [Input model](../financial_risk/scenarios.py) · [Data dictionary](data_dictionary.md)

### 2. Scenario calculation

`calculate_scenario` takes a `FinancialRecord` and a `Scenario`. It returns a `ScenarioResult` using only the supplied inputs.

1. Add the signed rate shock, in basis points, to the baseline rate. Reject any effective rate outside the model's permitted range.
2. Multiply revenue by `1 + revenue_change_pct / 100` and round to cents.
3. Multiply debt by the annual rate in basis points and divide by 120,000. This divides by 10,000 to express the rate as a fraction, then by 12 for a month of simple interest. Round that result to cents.
4. Subtract operating cost and monthly interest from adjusted revenue. Subtract baseline profit from scenario profit when formatting the comparison.

The `Decimal` type lets Python retain the specified decimal arithmetic, including rounding half a cent up. Python calculates the baseline once per company-month. The base run does work proportional to company-months × scenarios. The default 36 observations and four scenarios produce 144 results. [Scenario engine](../financial_risk/scenarios.py) · [Result formatting](../financial_risk/csv_io.py)

### 3. PostgreSQL

The project uses a dedicated, loopback-only cluster and dedicated writer role. The migration splits data into three relations.

| Relation | Key | Purpose |
|---|---|---|
| `finrisk.runs` | Run ID | Identify a snapshot and its model version. |
| `finrisk.financials` | Run ID, company, month | Keep financial inputs at one row per company-month. |
| `finrisk.scenarios` | Run ID, scenario | Keep revenue and rate shocks, with a stable display order. |

The `scenario_results` view joins each run's financials with its own scenarios and independently calculates the amounts with PostgreSQL `numeric`. To import a run, `database.py` sorts the inputs and hashes them together with the model version and scenario definitions. A database transaction inserts the run if the hash is new, loads its child rows and compares each result field with Python. A mismatch throws an error within the transaction, so the database rolls back the inserts. An identical import reuses the existing run, regardless of input row order. Existing runs are read and reconciled again on retry. [Migration](../sql/001_initial.sql) · [Loader and exporter](../financial_risk/database.py) · [Local cluster](../financial_risk/local_postgres.py)

The validation uses a second implementation on purpose. A rounding, unit-conversion or join mistake on one side can surface as a disagreement with the other. The hand-calculated test remains important because two implementations could share the same conceptual mistake. [Manual calculation test](../tests/test_scenarios.py) · [Database tests](../tests/test_database.py)

### 4. Dashboards and demo

`bi.py` validates the SQL export again against the domain function before building the report files. `tableau.py` defines the data source, worksheets, filter references and dashboard layout as workbook XML, then packages the exact CSV beside the workbook. `powerbi.py` generates a PBIP project. PBIR specifies visuals and filter bindings. TMDL defines the semantic model, and DAX builds the static table from the verified snapshot and aggregates the selected results.

Tableau's file format requires child dashboard zones before their container style. The generated workbook also declares the features that enable its sheet identifiers and Explain Data metadata. The regression test checks that order and metadata. [Workbook generator](../financial_risk/tableau.py) · [Tableau workbook schemas](https://github.com/tableau/tableau-document-schemas)

The Tableau workbook defines Company, Month and Scenario filters once in a shared view of the CSV source. Every worksheet references those three fields, so the trend and both profit-change charts use the same selection. [Workbook generator](../financial_risk/tableau.py)

Each scenario row includes one copy of the original baseline. Summing baseline across all four scenarios would count every company-month four times. The Power BI baseline measure filters to the baseline rows directly. The scenario totals use the scenario context and suppress a single scenario profit when multiple scenarios are mixed. The Tableau trend groups observations by scenario. The offline preview chooses one scenario for its headline cards and uses integer cents to roll up the displayed totals. [Publisher](../financial_risk/bi.py) · [Tableau builder](../financial_risk/tableau.py) · [Power BI builder](../financial_risk/powerbi.py) · [Offline preview](../financial_risk/preview.py)

The browser and Power BI break the profit change into two drivers. The revenue effect is scenario revenue minus baseline revenue. The interest effect is baseline interest expense minus scenario interest expense because higher interest lowers profit. The browser shows these exact values in the filtered CSV. Power BI uses measures in the active slicer context and counts each company-month with negative scenario profit as one loss period.

### 5. Sensitivity and historical context

`sensitivity.py` evaluates the Cartesian product of revenue shocks and rate shocks. The default six revenue values and five rate values yield 30 combinations. Each combination reports total baseline profit, shocked profit, the difference and how many company-months go into loss. You can restrict the grid to a particular company and month and supply your own shock values. [Sensitivity engine](../financial_risk/sensitivity.py)

For the browser explorer, Python calculates those 30 combinations for each company-month when it builds the HTML. The browser filters these results and adds up integer cents. It marks a cell unavailable if any selected observation falls outside the model’s permitted rate range. The tests check that selecting zero shocks reproduces the baseline and that the explorer's combined shock matches the reconciled preset for every company-month. [Browser snapshot](../financial_risk/preview.py) · [Browser interactions](../financial_risk/preview.html)

`macro.py` retrieves the All Items Singapore CPI series from data.gov.sg, validates the twelve requested entries, then writes a separate CSV. It reports absent months explicitly. The demo presents this historical series alongside the simulation as context. The scenario calculator uses the configured hypothetical shocks. [CPI retrieval code](../financial_risk/macro.py) · [Singapore Department of Statistics dataset](https://data.gov.sg/datasets/d_bdaff844e3ef89d39fceb962ff8f0791/view)

## Rehearse the technical explanation

| Question | What to explain |
|---|---|
| How can someone reproduce a result? | The seed, fixed scenarios, explicit units, versioned model and run hash identify the calculation inputs. The export can be reconciled field by field. |
| How does the importer recover from a bad load? | Validation runs before insert. The transaction rolls back on constraint violations or disagreement. A retry with the same content uses the same hash. |
| Why use a view? | It keeps the stored data at its natural grain and avoids storing copies of the same derived measures. The view calculates results consistently whenever they are queried. |
| Why use different tools for the same report? | Tableau provides the primary exploration view. Power BI demonstrates a semantic model and reusable DAX measures. Both take the same reconciled snapshot. |
| What constrains the interpretation? | The data is fictional and the model holds debt and costs fixed. The scenarios are sensitivity exercises under stated assumptions. |
