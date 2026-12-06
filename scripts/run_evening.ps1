# Evening runs on the full development data (6 Dec, after the collectors are stopped).
#
#   .\scripts\run_evening.ps1 -Stage laptop        # step 3: reports, features, laptop models
#   .\scripts\run_evening.ps1 -Stage after_colab   # step 5: after the Colab results are copied in
#
# Run from the repo root with the venv active. Stops at the first failing command.
param([Parameter(Mandatory)][ValidateSet("laptop", "after_colab")][string]$Stage)
$ErrorActionPreference = "Stop"

function Run([string]$what) {
    Write-Host "`n=== $what ===" -ForegroundColor Cyan
    $t = Get-Date
    Invoke-Expression $what
    if ($LASTEXITCODE -ne 0) { throw "FAILED: $what" }
    Write-Host ("    done in {0:N0} min" -f ((Get-Date) - $t).TotalMinutes) -ForegroundColor Green
}

if ($Stage -eq "laptop") {
    Run "python -m research.quality"
    Run "python -m research.archive_check"
    Run "python -m research.features"
    Run "python -m research.features_fine"
    Run "python -m research.ridge"
    Run "python -m research.nn"
    Run "python -m research.reference"
    Run "python -m research.regime"
    foreach ($f in "tanh", "relu", "leaky_relu", "gelu", "elu", "silu", "tanh_regime") {
        Run "python -m research.deep --family mlp_$f"
    }
    Write-Host "`nLaptop part done. Upload data\features\features_dev.parquet and features_fine_dev.parquet to Drive and run the Colab notebooks." -ForegroundColor Yellow
}
else {
    foreach ($m in "deep_rnn", "deep_transformer", "deep_rnn_raw", "deep_transformer_raw", "deep_transformer_mh", "deep_fine") {
        if (-not (Test-Path "reports\results\${m}_y5.json")) { throw "Missing reports\results\${m}_y5.json - copy the Colab results in first." }
    }
    Run "python -m research.combine"
    Run "python -m research.fine --b2"
    Run "python -m research.compare"
    Run "python -m research.importance"
    Write-Host "`nAll done. Send me reports\comparison.md, reports\importance.md, reports\data_quality.md, reports\archive_check.md and the reports\results folder (zipped)." -ForegroundColor Yellow
}
