<#
Open the three collectors, each in its own window with auto-restart:
    main capture (collector.toml), local order books (book.toml), extras (extras.toml).

Usage:
    powershell -ExecutionPolicy Bypass -File C:\dev\ravenTradingChallenge\scripts\start_all.ps1
#>
$runner = Join-Path $PSScriptRoot "run_forever.ps1"
foreach ($config in @("config\collector.toml", "config\book.toml", "config\extras.toml")) {
    Start-Process powershell -ArgumentList @(
        "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$runner`"", "-Config", $config
    )
    Start-Sleep -Seconds 2
}
