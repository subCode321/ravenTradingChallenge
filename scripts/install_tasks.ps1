<#
Run the three collectors as background Windows scheduled tasks (no terminal windows).

  * Start when Windows boots -- before anyone logs in -- so a Windows Update restart or a
    power cut followed by power-on brings them straight back.
  * No window: nothing to close by accident, and a Windows Terminal update can't kill them.
  * Each task runs run_forever.ps1, which restarts the collector if the process exits.
  * No time limit (Task Scheduler's default would kill a task after 3 days), keep running
    on battery, and start late if the PC was off at the scheduled moment.

Run ONCE from an *Administrator* PowerShell (Start menu -> right-click PowerShell ->
Run as administrator). Close any collector windows first. The lock file stops duplicates
anyway, but there's no point running both.

Check on them:  scripts\status.ps1      Stop them:  scripts\stop_all.ps1
Remove them:    scripts\install_tasks.ps1 -Uninstall
#>
#Requires -RunAsAdministrator
param([switch]$Uninstall)

$repo = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $PSScriptRoot "run_forever.ps1"
$tasks = [ordered]@{
    "RavenCollector-main"   = "config\collector.toml"
    "RavenCollector-book"   = "config\book.toml"
    "RavenCollector-extras" = "config\extras.toml"
}

# The earlier logon-only task is superseded by these.
Unregister-ScheduledTask -TaskName "RavenCollectors" -Confirm:$false -ErrorAction SilentlyContinue

if ($Uninstall) {
    foreach ($name in $tasks.Keys) {
        Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    }
    Write-Host "Removed the collector tasks. Run scripts\stop_all.ps1 if any collector is still running."
    exit 0
}

# S4U = "run whether the user is logged on or not", without storing your password.
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew
$trigger = New-ScheduledTaskTrigger -AtStartup

foreach ($name in $tasks.Keys) {
    $config = $tasks[$name]
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $repo `
        -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runner`" -Config $config"
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal `
        -Settings $settings -Description "Raven challenge collector ($config)" -Force | Out-Null
    Start-ScheduledTask -TaskName $name
    Write-Host "Installed and started $name ($config)"
}
Write-Host ""
Write-Host "Give them a minute, then check with:  powershell -ExecutionPolicy Bypass -File scripts\status.ps1"
