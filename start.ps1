# One-click start: local model + Telegram long polling (or the watchdog if the autostart task exists).
Set-Location -LiteralPath $PSScriptRoot
$serviceTask = Get-ScheduledTask -TaskName 'KlubOK-AlwaysOn' -ErrorAction SilentlyContinue
if ($serviceTask) {
    py scripts/manage_service.py start
    Start-ScheduledTask -TaskName 'KlubOK-AlwaysOn'
} else {
    py scripts/start_bot.py
}
