<#
Keep one collector process running: if it exits for any reason (crash, unhandled error),
log it and start it again. Ctrl+C or closing the window stops it for good.

Connection drops are already handled inside the collector; this covers the process itself.

Usage (from the repo folder):
    powershell -ExecutionPolicy Bypass -File scripts\run_forever.ps1 -Config config\collector.toml
#>
param(
    [Parameter(Mandatory = $true)][string]$Config
)

$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$python = Join-Path $repo ".venv\Scripts\python.exe"   # the project's venv, not conda/base
if (-not (Test-Path $python)) {
    Write-Error "No virtual environment at $python. Create it first (see collector\README.md)."
    exit 1
}

$name = [IO.Path]::GetFileNameWithoutExtension($Config)
try { $Host.UI.RawUI.WindowTitle = "collector: $name (auto-restart)" } catch { }  # no window when run as a task
New-Item -ItemType Directory -Force -Path (Join-Path $repo "logs") | Out-Null
$restartLog = Join-Path $repo "logs\restarts.log"

$delay = 5
while ($true) {
    $started = Get-Date
    & $python -m collector --config $Config
    $code = $LASTEXITCODE
    $ranFor = [int]((Get-Date) - $started).TotalSeconds

    # Back off if it keeps dying straight away (e.g. no network), reset after a good run.
    if ($ranFor -lt 60) { $delay = [Math]::Min($delay * 2, 300) } else { $delay = 5 }

    $line = "{0} {1} exited with code {2} after {3}s; restarting in {4}s" -f `
        (Get-Date).ToUniversalTime().ToString("o"), $name, $code, $ranFor, $delay
    Write-Host $line -ForegroundColor Yellow
    Add-Content -Path $restartLog -Value $line
    Start-Sleep -Seconds $delay
}
