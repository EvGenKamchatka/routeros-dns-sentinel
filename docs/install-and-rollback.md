# Установка и откат

## 1. Read-only подготовка

Выполните команды из [commands.md](commands.md): identity, resource, device-mode, NTP, DNS, static, scheduler, script/job и export. Убедитесь, что:

- `architecture-name` соответствует `arm`, `arm64` или `x86`;
- версия совпадает с проверенной конфигурацией;
- `scheduler=yes`, `fetch=yes`, NTP синхронизирован;
- известны исходные `servers`, `use-doh-server`, `verify-doh-cert`, disabled прежнего сторожа и наличие `doh-ca-update`;
- bootstrap записи не конфликтуют с существующими.

## 2. Локальная конфигурация

Скопируйте `routeros/config.example.rsc` в `routeros/config.local.rsc` и заполните все `expected*` и `original*`. Этот файл содержит реальные значения устройства и исключён из Git. Его нельзя прикладывать к issue, публиковать или отправлять внешней модели.

## 3. Файлы на роутере

Загрузите через Files/SCP в корень хранилища:

- `config.local.rsc`;
- `preflight.rsc`;
- `install.rsc`;
- `dns-sentinel.rsc`;
- `rollback.rsc`;
- `ca-update.rsc`, если обновление CA отсутствует.

Исходники берутся из этих файлов через `/file get … contents`; скачивание кода из GitHub во время установки не требуется.

## 4. Preflight и install

После явного согласия на изменения выполните:

```routeros
/import file-name=config.local.rsc
/import file-name=preflight.rsc
/import file-name=install.rsc
```

Preflight останавливается при неизвестной архитектуре/версии, NTP unsynchronized, выключенных scheduler/fetch, втором watchdog, конфликте static или CA. Install восстанавливает disabled прежнего сторожа при ошибке, но частичные DNS-записи могут остаться; поэтому слепой повтор запрещён.

После установки проверьте:

```routeros
/ip dns print
/ip dns static print detail show-ids
/system scheduler print detail show-ids
/system script job print detail
/log print where message~"dns-sentinel"
```

Затем выполните свежие NOERROR/NXDOMAIN через роутер с клиентской стороны. Не очищайте DNS-кэш для проверки.

## 5. Откат

Сохраните тот же `config.local.rsc`. Выполните:

```routeros
/import file-name=config.local.rsc
/import file-name=rollback.rsc
```

Rollback принимает только известные состояния Google/Cloudflare DoH, пустой DoH с разрешёнными plain DNS или исходную конфигурацию. Он удаляет только `testTag` и объекты проекта, восстанавливает исходные DNS, disabled прежнего сторожа и наличие CA update.

При неизвестном DoH, неожиданных plain servers, дублях или более двух testTag сценарий останавливается. Сначала нужен read-only разбор; повторный rollback вслепую запрещён.

Проверьте исходные `/ip dns print`, static, scheduler/script и свежие ответы. Успешный импорт сам по себе доказательством не является.
