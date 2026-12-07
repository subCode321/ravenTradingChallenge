# Runs on the full development data (after the collectors are stopped).
#
#   .\scripts\run_evening.ps1 -Stage features      # laptop: feature files + data reports (then use notebooks\colab_all.ipynb)
#   .\scripts\run_evening.ps1 -Stage laptop        # or: features, then every model on the laptop
#   .\scripts\run_evening.ps1 -Stage after_colab   # after the Colab results are copied into reports\results
#
# Run from the repo root with the venv active. A failing model run stops the script; a failing
# report (data quality, archive check) only prints a warning, so it cannot block the models.
# Steps are ordered by importance: if time runs out, Ctrl+C after the "ESSENTIAL DONE" line.
param([Parameter(Mandatory)][ValidateSet("features", "laptop", "after_colab")][string]$Stage)
$ErrorActionPreference = "Stop"

function Run([string]$what, [switch]$Soft) {
    Write-Host "`n=== $what ===" -ForegroundColor Cyan
    $t = Get-Date
    Invoke-Expression $what
    if ($LASTEXITCODE -ne 0) {
        if ($Soft) { Write-Host "    WARNING: failed, continuing: $what" -ForegroundColor Red; return }
        throw "FAILED: $what"
    }
    Write-Host ("    done in {0:N0} min" -f ((Get-Date) - $t).TotalMinutes) -ForegroundColor Green
}

if ($Stage -eq "features") {
    Run "python -m research.features"
    Run "python -m research.features_fine"
    Write-Host "`nFeatures rebuilt. Upload data\features\features_dev.parquet and features_fine_dev.parquet to My Drive/raven and start notebooks\colab_all.ipynb now." -ForegroundColor Yellow
    Run "python -m research.quality" -Soft
    Run "python -m research.archive_check" -Soft
    Write-Host "`nDone. Send me reports\data_quality.md and reports\archive_check.md." -ForegroundColor Yellow
}
elseif ($Stage -eq "laptop") {
    Run "python -m research.features"
    Run "python -m research.features_fine"
    Write-Host "`nFeatures rebuilt. You can upload data\features\features_dev.parquet and features_fine_dev.parquet to Drive and start Colab now." -ForegroundColor Yellow
    Run "python -m research.ridge"
    Run "python -m research.reference"
    Run "python -m research.nn"
    Run "python -m research.deep --family mlp_tanh"
    Run "python -m research.deep --family mlp_tanh_regime"
    Write-Host "`n===== ESSENTIAL DONE: everything the holdout needs from the laptop =====" -ForegroundColor Yellow
    Run "python -m research.quality" -Soft
    Run "python -m research.archive_check" -Soft
    Run "python -m research.regime" -Soft
    foreach ($f in "relu", "leaky_relu", "gelu", "elu", "silu") {
        Run "python -m research.deep --family mlp_$f" -Soft
    }
    Write-Host "`nLaptop part done." -ForegroundColor Yellow
}
else {
    if (-not (Test-Path "reports\results\deep_transformer_y5.json")) {
        throw "Missing reports\results\deep_transformer_y5.json - copy the Colab results in first (the Transformer is needed for B and the holdout)."
    }
    foreach ($m in "deep_rnn", "deep_rnn_raw", "deep_transformer_raw", "deep_transformer_mh", "deep_fine") {
        if (-not (Test-Path "reports\results\${m}_y5.json")) { Write-Host "    note: $m not found, it will be left out of the comparison" -ForegroundColor DarkYellow }
    }
    Run "python -m research.combine"
    if (Test-Path "reports\results\deep_fine_y5.json") { Run "python -m research.fine --b2" -Soft }
    Run "python -m research.compare"
    Run "python -m research.importance" -Soft
    Write-Host "`nAll done. Send me reports\comparison.md, reports\importance.md, reports\data_quality.md, reports\archive_check.md and the reports\results folder (zipped)." -ForegroundColor Yellow
}
