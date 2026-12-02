<#
Stop every collector (background tasks and any window-based copies), e.g. before a
`git pull` that changes collector code. Start them again with:
    Get-ScheduledTask -TaskName "RavenCollector-*" | Start-ScheduledTask

A forced stop loses whatever was still buffered in memory (at most one flush interval,
60 s); the gap appears in the data-quality report like any other.
#>
Get-ScheduledTask -TaskName "RavenCollector-*" -ErrorAction SilentlyContinue | Stop-ScheduledTask

# The restart loops first, so they can't relaunch the collectors we stop next.
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
    Where-Object { $_.CommandLine -match "run_forever.ps1" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -match "-m collector" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Write-Host "All collectors stopped."
