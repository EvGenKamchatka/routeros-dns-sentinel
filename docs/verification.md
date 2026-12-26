# Проверка

## Текущий статус

- Host unit/contract tests: доступны, команда `python -m unittest discover -s tests -v`.
- Public-data scan: доступен, команда `python tools/check_public.py .`.
- CHR x86 7.24.6: **NOT RUN**.
- Физические `arm` 7.24.6/7.25: **NOT RUN**.
- `arm64`: **NOT RUN**.

Отсутствие прогона не обозначается как PASS. Дата и фактический результат добавляются только после выполнения.

## CHR smoke

Требуется изолированный CHR, а не действующий роутер.

1. Загрузить config/preflight/install/watchdog/rollback и выполнить `/import file-name=install.rsc verbose=yes dry-run`. Ожидать отсутствие изменений и синтаксических ошибок.
2. Заполнить generic `config.local.rsc`, применить install и проверить один новый scheduler и bootstrap записи.
3. Для каждого состояния получить свежий корректный NOERROR и NXDOMAIN.
4. Сымитировать отказ каждого endpoint; после трёх серий проверить переход ровно в следующее состояние.
5. Подменить ответ canary и ожидать `SUBSTITUTED`, пропуск Cloudflare plain на 6 часов.
6. Убрать IP-связность и ожидать `UPLINK` без изменения конфигурации.
7. Проверить паузу 5 минут, возврат через 60 минут и backoff 1/3/6 часов без flapping.
8. Прервать apply после части записей; слепой повтор запрещён, сначала read-only разбор.
9. Выполнить rollback и сверить исходные DNS, disabled прежнего сторожа, static/FWD и наличие CA update.

## Аппаратные проверки

На 32-битном `arm` отдельно подтверждаются запрет Quad9 DoH, работа Google/Cloudflare HTTP/1.1, plain Quad9 и финальный Yandex. На `arm64` и `x86` HTTP/2 включается только после проверки конкретной версии. Реальные адреса и DNS-логи в протокол не включаются.
