Set-Location -LiteralPath $PSScriptRoot
$serviceTask = Get-ScheduledTask -TaskName 'KlubOK-AlwaysOn' -ErrorAction SilentlyContinue
if ($serviceTask) {
    python scripts/manage_service.py start
    Start-ScheduledTask -TaskName 'KlubOK-AlwaysOn'
} else {
    python scripts/start_bot.py
}
