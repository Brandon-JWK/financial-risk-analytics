param(
    [string]$OutputDir = "",
    [int]$Seed = 42,
    [switch]$IncludeCpi
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$projectPython = Join-Path $projectRoot ".venv\Scripts\python.exe"

function Invoke-ProjectPython {
    & $projectPython -B @args
    if ($LASTEXITCODE -ne 0) {
        throw "Project command failed with exit code $LASTEXITCODE."
    }
}

Push-Location -LiteralPath $projectRoot
try {
    if (-not (Test-Path -LiteralPath $projectPython -PathType Leaf)) {
        throw "Create the project virtual environment and install both requirements files first."
    }
    if (-not $OutputDir) {
        $OutputDir = Join-Path "data" ("showcase-" + (Get-Date -Format "yyyyMMdd-HHmmss-fff"))
    }
    if (Test-Path -LiteralPath $OutputDir) {
        throw "Choose a fresh output directory. This path already exists: $OutputDir"
    }

    $pythonRun = Join-Path $OutputDir "python"
    $sqlRun = Join-Path $OutputDir "postgres"
    $biReports = Join-Path $OutputDir "bi"
    $preview = Join-Path $OutputDir "preview"
    Invoke-ProjectPython -m financial_risk.local_postgres start
    Invoke-ProjectPython -m financial_risk --seed $Seed --output-dir $pythonRun
    $runId = Invoke-ProjectPython -m financial_risk.database load --input (Join-Path $pythonRun "financials.csv") --print-id
    Invoke-ProjectPython -m financial_risk.database export --run $runId --output-dir $sqlRun
    Invoke-ProjectPython -m financial_risk.bi --run-dir $sqlRun --output-dir $biReports
    Invoke-ProjectPython -m financial_risk.sensitivity --input (Join-Path $sqlRun "financials.csv") --output (Join-Path $OutputDir "sensitivity.csv")
    $previewArguments = @("-m", "financial_risk.preview", "--run-dir", $sqlRun, "--output-dir", $preview)
    if ($IncludeCpi) {
        $cpiPath = Join-Path $OutputDir "singapore-cpi-2025.csv"
        Invoke-ProjectPython -m financial_risk.macro --year 2025 --output $cpiPath
        $previewArguments += @("--cpi", $cpiPath)
    }
    Invoke-ProjectPython @previewArguments
    Write-Output "Demo entry point: $(Join-Path $preview 'index.html')"
    Write-Output "Reconciled database run: $runId"
}
finally {
    Pop-Location
}
