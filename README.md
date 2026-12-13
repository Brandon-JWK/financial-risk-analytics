# Financial Risk & Scenario Analytics

Compare how changes in revenue and borrowing rates affect the monthly pre-tax profit of fictional companies. The platform validates synthetic financials, checks independent Python and PostgreSQL calculations, and builds local reports from the same reconciled results.

[Code walkthrough](docs/code_walkthrough.md) · [Portfolio case study](docs/case_study.md) · [Data dictionary](docs/data_dictionary.md)

## Open the demo

The release contains three dashboards built from the same synthetic snapshot. Open the downloads offline. [GitHub release](https://github.com/Brandon-JWK/financial-risk-analytics/releases/latest)

| Download | How to open it |
|---|---|
| `index.html` | Open in a browser for the interactive demo. |
| `Financial.Risk.twbx` | Open in Tableau Desktop. Press `F7` for Presentation Mode. Tableau uses its animation preferences when filters change. |
| `financial-risk-power-bi.zip` | Select **Extract All**, then open `Risk.pbip` in Power BI Desktop. Use **Home → Refresh** if the model opens without data. Hold Ctrl while clicking **Clear filters** in Desktop edit mode. |
| `dashboard.png` | Preview the current browser dashboard. |

[Browser dashboard](docs/evidence/demo.png) · [Shock explorer](docs/evidence/shock-explorer.png) · [Mobile shock explorer](docs/evidence/shock-explorer-mobile.png)

[Earlier Tableau screenshot](docs/evidence/tableau.png) · [Earlier Power BI screenshot](docs/evidence/power-bi.png)

## Rebuild the full demo

Python 3.12 and PostgreSQL 18 are the prerequisites. In this repository, install the pinned dependencies in the local environment and run the PowerShell demo script.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-db.txt
.\scripts\build-demo.ps1 -OutputDir data/my-showcase -IncludeCpi
```

Choose a fresh output directory. Omit `-OutputDir` to create a timestamped folder under `data/`. The script prints the path to `preview/index.html`. The build contains the Python and PostgreSQL CSVs, the Tableau workbook, the Power BI project and sensitivity results. `-IncludeCpi` adds historical Singapore CPI from data.gov.sg and requires an internet connection.

| File | How to view it |
|---|---|
| `preview/index.html` | Open in a browser and filter by company, month and scenario. |
| `bi/Financial Risk.twbx` | Open the packaged workbook in Tableau. The file contains its source CSV. |
| `bi/PowerBI/Risk.pbip` | Open the project in Power BI Desktop and select **Home → Refresh** if the model has no cached data. Keep the entire Power BI folder together. |
| `preview/scenario_totals.csv` | Compare with the dashboard table or with [the PostgreSQL reconciliation query](sql/reconcile.sql). |
| `sensitivity.csv` | Review 30 shock combinations, including the number of company-months with a loss. |

## Dashboard design

- Edit [`preview.html`](financial_risk/preview.html) for the browser dashboard. Use **Inspect month**, the arrow buttons or the chart to see exact values. Choose shocks from the grid or dropdowns. **Download filtered CSV** exports the selected preset and period. The browser honours your reduced-motion preference.
- Edit [`tableau.py`](financial_risk/tableau.py) for the worksheet layouts, shared filters and workbook animation setting. **Company**, **Month** and **Scenario** apply to all three charts. Hover over a mark for exact amounts. [Tableau animation controls](https://help.tableau.com/current/pro/desktop/en-us/formatting_animations.htm)
- Edit [`powerbi.py`](financial_risk/powerbi.py) for the native Power BI page. **Clear filters** clears the three slicers together. [`presentation.py`](financial_risk/presentation.py) holds the shared native report headings and scenario labels. [Power BI slicer controls](https://learn.microsoft.com/power-bi/create-reports/buttons-apply-all-clear-all-slicers)

### Read the results

- **Change vs baseline** is scenario pre-tax profit minus baseline pre-tax profit. The revenue effect and interest effect add up to that change because the model holds operating costs fixed.
- **Loss periods** counts selected company-months with scenario pre-tax profit below zero. This can be greater than zero even when total portfolio profit is positive.
- The browser’s **Shock explorer** applies the selected **Company** and **Month** filters to all 30 combinations. Select a cell for exact profit, change and loss count. The overview’s **Scenario** filter continues to control the preset comparison.

## Run locally

Use Python 3.12 and run these commands from this repository in PowerShell. Create the virtual environment and install the development dependencies once. The calculator itself uses the Python standard library.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m financial_risk --seed 42 --output-dir data/my-run
.\.venv\Scripts\python.exe -m pytest -q
```

The seeded run produces `financials.csv` with 36 company-months and `scenario_results.csv` with 144 results. Each result covers one company, month and scenario. Use a fresh output directory for each run so earlier results stay available for comparison. The same seed on Python 3.12 reproduces both files.

To validate and rerun an existing synthetic input CSV, use `--input` in place of `--seed`.

```powershell
.\.venv\Scripts\python.exe -m financial_risk --input data/my-run/financials.csv --output-dir data/replay
```

## How the model works

| Scenario | Revenue change | Annual rate change |
|---|---:|---:|
| Baseline | 0% | 0 bp |
| Revenue decline | −10% | 0 bp |
| Rate increase | 0% | +200 bp |
| Combined | −10% | +200 bp |

A basis point is one hundredth of a percentage point. Adding 200 basis points to a 6% annual rate gives 8%. Each scenario holds operating cost and debt fixed. It applies the new annual rate to the full debt balance immediately and divides annual interest by 12 to estimate one month's interest.

The calculator rounds revenue and interest to cents using decimal arithmetic and half-up rounding. Pre-tax profit is revenue less operating cost and interest. Profit delta is scenario pre-tax profit minus baseline pre-tax profit.

For a company with monthly revenue of S$100,000, operating cost of S$80,000 and debt of S$120,000 at 6%, the baseline interest expense is S$600 and pre-tax profit is S$19,400. Under the combined scenario, revenue falls to S$90,000 and interest rises to S$800. Pre-tax profit falls to S$9,200, a S$10,200 decline.

## Store and verify a run in PostgreSQL

The database tools use PostgreSQL 18 and Psycopg. The Windows bootstrap starts an independent, loopback-only cluster in your local application data on port 55432. It keeps generated local connection details out of the repo and leaves your existing PostgreSQL services alone. Set `FINRISK_PG_BIN` in PowerShell if PostgreSQL is in a different installation directory.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-db.txt
.\.venv\Scripts\python.exe -m financial_risk.local_postgres start
.\.venv\Scripts\python.exe -m financial_risk.database load --input data/my-run/financials.csv
.\.venv\Scripts\python.exe -m financial_risk.database export --output-dir data/my-sql-run
$env:FINRISK_TEST_POSTGRES = "1"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q
Remove-Item Env:FINRISK_TEST_POSTGRES
```

The project stores financial inputs and definitions in typed tables. The SQL view calculates results independently. The loader compares each field with Python and rolls back the load if they differ. Reimporting the same inputs under the same model version and scenario definitions reuses the existing run ID. Export accepts `--run <run_id>` for a particular saved run and otherwise uses the most recently created run.

The project user is `finrisk_writer`, with SELECT and INSERT permissions on the input tables and SELECT on the results view. The database is `finrisk` at `127.0.0.1:55432`. To connect to an existing dedicated project database, apply the schema and grant the writer permissions before setting `FINRISK_DATABASE_URL` in PowerShell. `.env.example` shows the variable syntax. Use the project Python executable to run `-m financial_risk.local_postgres stop` when you finish. [Initial SQL](sql/001_initial.sql)

To inspect the project cluster in pgAdmin, run `python -m financial_risk.local_postgres pgadmin-config` using the project environment. Import the printed JSON file through **Tools → Import/Export Servers** and keep any existing servers. The connection uses the project writer role. The generated password file stays in local application data. Open the database's Query Tool to run the reconciliation query. [Reconciliation SQL](sql/reconcile.sql) · [pgAdmin import documentation](https://www.pgadmin.org/docs/pgadmin4/latest/import_export_servers.html)

## Run a custom sensitivity grid

```powershell
.\.venv\Scripts\python.exe -m financial_risk.sensitivity --input data/my-sql-run/financials.csv --output data/custom-grid.csv --company FICTIONAL_A --month 2025-01 --revenue-pct -10 --revenue-pct -25 --rate-bps 0 --rate-bps 200
```

This produces a grid for the selected company-month across two revenue shocks and two annual rate shocks. The fixture generator, replay and BI export do not depend on the CPI API. The browser demo presents CPI as observed historical context.

## Project layout

- `financial_risk/generate_data.py` creates reproducible fictional observations.
- `financial_risk/scenarios.py` validates model inputs and calculates one company-month and scenario without file or database access.
- `financial_risk/csv_io.py` validates CSV structure and company-month uniqueness, then stages both outputs before finalising a run.
- `financial_risk/database.py` imports, reconciles and exports immutable runs.
- `financial_risk/local_postgres.py` provisions the local cluster and writer role.
- `sql/001_initial.sql` defines the run, input and scenario tables and the independent SQL calculation.
- `financial_risk/bi.py` verifies the snapshot and generates Tableau and Power BI artifacts.
- `financial_risk/sensitivity.py` evaluates custom shock grids and `financial_risk/macro.py` retrieves historical CPI.
- `financial_risk/preview.py` builds the offline demo and scenario totals.
- `tests/` covers manual calculations, CSV validation, idempotency, rollback, reconciliation, report contents and sensitivity.
- [Data dictionary](docs/data_dictionary.md) defines the CSV contract and units.

The model is a static sensitivity exercise. It assumes constant debt, immediate repricing and fixed costs within each scenario. It omits seasonality, maturities, taxes and balance-sheet changes.
