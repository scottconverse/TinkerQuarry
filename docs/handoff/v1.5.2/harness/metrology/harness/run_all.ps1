# Re-run the whole harness: self-test, measurement, report.
# Usage: .\run_all.ps1 -Config <cases.json> -OutDir <dir>
param(
    [Parameter(Mandatory = $true)][string]$Config,
    [Parameter(Mandatory = $true)][string]$OutDir
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv312\Scripts\python.exe"
$harness = $PSScriptRoot

Push-Location $harness
try {
    & $py -m metrology.cli selftest --outdir (Join-Path $root "self-test")
    if ($LASTEXITCODE -ne 0) { throw "self-test failed" }
    & $py -m metrology.cli measure --config $Config --outdir $OutDir
    if ($LASTEXITCODE -ne 0) { throw "measurement failed" }
    & $py -m metrology.report --results (Join-Path $OutDir "metrology-results.json") --out (Join-Path $OutDir "metrology-report.md")
    if ($LASTEXITCODE -ne 0) { throw "report failed" }
}
finally {
    Pop-Location
}
Write-Output "done: $OutDir"
