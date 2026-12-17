$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = (& py -c 'import sys;print(sys.executable)').Trim()
$pythonWindowless = Join-Path (Split-Path -Parent $pythonPath) 'pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonWindowless)) { throw 'pythonw.exe was not found' }
$watchdogPath = Join-Path $projectRoot 'scripts\supervise_bot.py'
$accountName = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$taskName = 'KlubOK-AlwaysOn'
$action = New-ScheduledTaskAction -Execute $pythonWindowless -Argument ('"{0}"' -f $watchdogPath) -WorkingDirectory $projectRoot
$login = New-ScheduledTaskTrigger -AtLogOn -User $accountName
$periodic = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$principal = New-ScheduledTaskPrincipal -UserId $accountName -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger @($login,$periodic) -Principal $principal -Settings $settings -Description 'KlubOK bot watchdog: logon startup, crash recovery, local model recovery.' -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Output 'KlubOK-AlwaysOn installed and started.'
