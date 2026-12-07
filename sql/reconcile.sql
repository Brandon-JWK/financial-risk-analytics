-- Run in pgAdmin against the dedicated finrisk database.
-- The latest run is chosen by its creation time. Reimports keep the original run.
WITH latest AS (
    SELECT run_id
    FROM finrisk.runs
    ORDER BY created_at DESC, run_id DESC
    LIMIT 1
)
SELECT
    scenario_id,
    count(*) AS company_months,
    sum(baseline_pre_tax_profit_sgd) AS baseline_pre_tax_profit_sgd,
    sum(scenario_pre_tax_profit_sgd) AS scenario_pre_tax_profit_sgd,
    sum(profit_delta_sgd) AS profit_delta_sgd
FROM finrisk.scenario_results
JOIN latest USING (run_id)
GROUP BY scenario_id, position
ORDER BY position;
