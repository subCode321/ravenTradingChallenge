<#
Start all three collectors automatically whenever you log in to Windows (e.g. after a
restart). Run once. To undo:  Unregister-ScheduledTask -TaskName RavenCollectors

Note: Windows must reach your desktop (you log in) for this to fire. Pausing Windows
Update for the week avoids unattended restarts in the first place.
#>
$startAll = Join-Path $PSScriptRoot "start_all.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -WindowStyle Minimized -File `"$startAll`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
Register-ScheduledTask -TaskName "RavenCollectors" -Action $action -Trigger $trigger `
    -Description "Raven challenge: start BTC data collectors at logon" -Force | Out-Null
Write-Host "Registered: the collectors will start automatically when $env:USERNAME logs in."
