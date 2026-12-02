<#
Is everything still collecting? Shows the tasks, the running collector processes, how
fresh the newest file of each table is, recent restarts, and when Windows last booted.

    powershell -ExecutionPolicy Bypass -File scripts\status.ps1
#>
$repo = Split-Path -Parent $PSScriptRoot

Write-Host "`n== Windows last booted: $((Get-CimInstance Win32_OperatingSystem).LastBootUpTime)"

Write-Host "`n== Scheduled tasks"
Get-ScheduledTask -TaskName "RavenCollector-*" -ErrorAction SilentlyContinue |
    Select-Object TaskName, State | Format-Table -AutoSize

Write-Host "== Running collectors (expect 3)"
# A venv's python.exe on Windows is a small launcher that starts the real interpreter as a
# child process, so each collector shows up twice. List only the top-level one.
$collectors = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -match "-m collector" }
$ids = $collectors.ProcessId
$collectors | Where-Object { $ids -notcontains $_.ParentProcessId } |
    Select-Object ProcessId, CreationDate,
        @{ n = "Config"; e = { ($_.CommandLine -split "--config ")[1] } } |
    Format-Table -AutoSize

Write-Host "== Newest data file per table (should be under ~2 minutes old)"
Get-ChildItem (Join-Path $repo "data") -Directory -ErrorAction SilentlyContinue | ForEach-Object {
    $newest = Get-ChildItem $_.FullName -Recurse -File -Filter *.parquet |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($newest) {
        [pscustomobject]@{
            Table      = $_.Name
            NewestFile = $newest.LastWriteTime
            AgeMinutes = [math]::Round(((Get-Date) - $newest.LastWriteTime).TotalMinutes, 1)
        }
    }
} | Format-Table -AutoSize

Write-Host "== Recent restarts (logs\restarts.log)"
Get-Content (Join-Path $repo "logs\restarts.log") -Tail 5 -ErrorAction SilentlyContinue

$size = (Get-ChildItem (Join-Path $repo "data") -Recurse -File -ErrorAction SilentlyContinue |
    Measure-Object Length -Sum).Sum / 1GB
$free = (Get-PSDrive -Name (Split-Path -Qualifier $repo).TrimEnd(":")).Free / 1GB
Write-Host ("`n== Data size {0:N2} GB, disk free {1:N1} GB`n" -f $size, $free)
