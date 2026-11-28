# Материалы проверки

- acceptance/ — 26 технических обращений / 83 события, не реальные пользователи.
- integrity_demo/ — подмена в копии синтетического журнала, исходник сохранён.
- live_snapshot/ — снимок обезличенного Telegram-журнала (1 технический запрос).
- process_acceptance/ — PM4Py-граф и статистика технического прогона.
- process_live/ — отдельный анализ снимка Telegram-журнала.
- unit_tests.txt — 18 успешных тестовых методов.
- bug_reproduction.json — два воспроизведения дефектов прежнего кода.

Для примера проверки: `python scripts/verify_log.py submission/acceptance/events.jsonl`.
Проверка изменённой копии должна завершиться с ошибкой и кодом 1:
`python scripts/verify_log.py submission/integrity_demo/tampered/events.jsonl`.
Токен, Telegram ID и переписка в материалы не включены.
