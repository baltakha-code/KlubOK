# Материалы проверки

Актуальные успешные результаты:
- acceptance_v3/RESULTS.md - 26/26 сценариев; 26 обращений / 84 события.
- unit_tests_latest.txt - 25 успешных методов.
- model_final/results.json - настоящая qwen2.5:1.5b, 12/15 без правил.
- model_integration_v2/results.json - 8/8 в полной связке, четыре выбора модели.
- model_network_outage/ - реальный отказ соединения и запасной ответ.
- live_snapshot_v2/ и telegram_smoke.json - Telegram-проверка: модель, очередь, закрытие.
- process_acceptance_v3/, process_model_v2/, process_live_v2/ - соответствующие карты PM4Py.
- integrity_demo/ - подмена второй записи обнаружена, исходник сохранён.
- model_runtime.json - версия и отпечатки модели/исполняемого файла, без токена.

Ранние результаты сохранены как история доработки. acceptance_v2 - НЕУДАЧНЫЙ
прогон, помеченный ABORTED. Его контрольная проверка намеренно не проходит.
model_live*, model_qwen25* и model_integration - ранние варианты, не итоговая
оценка. Первые acceptance/, live_snapshot/ и unit_tests.txt относятся к первой версии.

Проверка актуального журнала:
`python scripts/verify_log.py submission/acceptance_v3/events.jsonl`.
Изменённая копия должна дать ошибку и код 1:
`python scripts/verify_log.py submission/integrity_demo/tampered/events.jsonl`.

Все тестовые обращения технические. Они не выданы за ответы участников опроса.
Токен и Telegram ID в материалы не включены. Имена авторов есть только в отчёте.

Добавлено 17.12.2026 (локальная нейросеть, подробности в docs/RECOVERY_20261217.md):
- live_telegram_20261217/ - журнал реальных обращений в Telegram, 70 событий; 5 подряд model_selected.
- model_bench_*_20261217/, model_final_20261217/ - замеры qwen2.5:1.5b/3b на 15 вопросах; через код агента 14/15 (3b).
- unit_tests_20261217.txt - 29 тестов Python; acceptance_v4_20261217/ - 26/26 (модель в нём имитируется отказом).
