CREATE SCHEMA IF NOT EXISTS finrisk;

CREATE TABLE IF NOT EXISTS finrisk.runs (
    run_id text PRIMARY KEY CHECK (run_id ~ '^[a-f0-9]{64}$'),
    model_version text NOT NULL CHECK (model_version = '1'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS finrisk.financials (
    run_id text REFERENCES finrisk.runs,
    company_id text CHECK (company_id ~ '^[A-Z][A-Z0-9_]{0,39}$'),
    month date CHECK (extract(day FROM month) = 1),
    revenue_sgd numeric(14, 2) NOT NULL CHECK (revenue_sgd >= 0 AND revenue_sgd <> 'NaN'),
    operating_cost_sgd numeric(14, 2) NOT NULL CHECK (operating_cost_sgd >= 0 AND operating_cost_sgd <> 'NaN'),
    debt_sgd numeric(14, 2) NOT NULL CHECK (debt_sgd >= 0 AND debt_sgd <> 'NaN'),
    annual_rate_bps integer NOT NULL CHECK (annual_rate_bps BETWEEN 0 AND 10000),
    PRIMARY KEY (run_id, company_id, month)
);

CREATE TABLE IF NOT EXISTS finrisk.scenarios (
    run_id text REFERENCES finrisk.runs,
    scenario_id text CHECK (scenario_id ~ '^[a-z][a-z0-9_]{0,39}$'),
    position integer NOT NULL CHECK (position >= 0),
    revenue_change_pct numeric NOT NULL CHECK (revenue_change_pct BETWEEN -100 AND 100),
    annual_rate_shock_bps integer NOT NULL CHECK (annual_rate_shock_bps BETWEEN -10000 AND 10000),
    CHECK (scenario_id <> 'baseline' OR (position = 0 AND revenue_change_pct = 0 AND annual_rate_shock_bps = 0)),
    PRIMARY KEY (run_id, scenario_id),
    UNIQUE (run_id, position)
);

CREATE OR REPLACE VIEW finrisk.scenario_results AS
WITH amounts AS (
    SELECT
        f.*,
        s.scenario_id,
        s.position,
        s.revenue_change_pct,
        s.annual_rate_shock_bps,
        round(f.revenue_sgd * (1 + s.revenue_change_pct / 100), 2) AS scenario_revenue_sgd,
        f.annual_rate_bps + s.annual_rate_shock_bps AS scenario_annual_rate_bps,
        round(f.debt_sgd * f.annual_rate_bps / 120000.00000000, 2) AS baseline_interest_expense_sgd,
        round(f.debt_sgd * (f.annual_rate_bps + s.annual_rate_shock_bps) / 120000.00000000, 2)
            AS scenario_interest_expense_sgd
    FROM finrisk.financials AS f
    JOIN finrisk.scenarios AS s USING (run_id)
), profits AS (
    SELECT
        *,
        revenue_sgd - operating_cost_sgd - baseline_interest_expense_sgd AS baseline_pre_tax_profit_sgd,
        scenario_revenue_sgd - operating_cost_sgd - scenario_interest_expense_sgd AS scenario_pre_tax_profit_sgd
    FROM amounts
)
SELECT
    *,
    scenario_pre_tax_profit_sgd - baseline_pre_tax_profit_sgd AS profit_delta_sgd
FROM profits;
