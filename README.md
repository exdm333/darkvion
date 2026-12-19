# darkvion
## Панель Darkvion в Telegram

Владелец из `OWNER_ID` отправляет боту в личном чате `/admin` и нажимает «Открыть панель».
Панель читает таблицу users. Пользователи попадают туда через /start. Показатель «сегодня»
считается с полуночи по времени PostgreSQL, даты в карточке отображаются в часовом поясе устройства.
После 30 минут откройте панель заново. По прямой ссылке без подписанного Telegram initData список недоступен.

### Подготовка

Нужны Docker с Compose v2, токен от @BotFather и числовой Telegram ID владельца.
Для локальной проверки используйте отдельного бота. При запуске существующий код бота
удаляет webhook и ожидающие обновления. Не запускайте две копии polling с одним токеном.

В корне проекта скопируйте шаблон, если файла ещё нет.

```sh
cp -n .env.example .env
chmod 600 .env
```

Заполните .env. Задайте BOT_TOKEN, OWNER_ID, DATABASE_USERNAME, DATABASE_NAME,
DATABASE_PASSWORD и REDIS_PASSWORD. Для новой установки используйте разные случайные пароли
(дважды выполните `openssl rand -hex 32`). Для существующей базы сохраните действующие реквизиты.
В Compose нужны DATABASE_SCHEME=postgresql+asyncpg, DATABASE_HOST=database, DATABASE_PORT=5432,
REDIS_HOST=redis, REDIS_PORT=6379, REDIS_DB=0 и DEFAULT_LOCALE=ru.

### Локально

1. Установите cloudflared и запустите в отдельном терминале
   `cloudflared tunnel --url http://127.0.0.1:8080`.
2. Впишите полученный публичный адрес в .env как `ADMIN_WEBAPP_URL=https://....trycloudflare.com`.
   Нужен корень сайта без подкаталога. При смене адреса пересоздайте bot и запросите новую кнопку.
3. Выполните команды запуска ниже. Оставьте туннель работающим.

### На сервере

Направьте DNS поддомена на сервер, откройте TCP 80 и 443 и задайте
`ADMIN_WEBAPP_URL=https://admin.example.com` со своим доменом. Для Caddy, установленного
на самом сервере, добавьте в /etc/caddy/Caddyfile следующий блок и перезагрузите конфигурацию
командой `sudo systemctl reload caddy`.

```caddy
admin.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Порт 8080 доступен только на сервере. Сохраняйте заголовок X-Telegram-Init-Data при
проксировании и не записывайте его в логи. Не кешируйте /api/. Отдельная регистрация
Main Mini App в BotFather для inline-кнопки не требуется.

### Запуск из корня проекта в обоих случаях

```sh
docker compose build bot panel
docker compose up -d --wait database redis
docker compose run --rm --no-deps bot python -m alembic upgrade head
docker compose up -d panel bot
docker compose ps
docker compose logs --tail=50 panel bot
```

Проверьте `curl -i http://127.0.0.1:8080/api/users` (ожидается 401 без Telegram).
В Telegram отправьте /start и /admin. Для проверки авторизации из окружения Python 3.12
с заполненным .env выполните `poetry run python -m unittest discover -s tests`.
При наличии готовых PostgreSQL и Redis можно запустить процессы отдельно
через `poetry install --no-root`, `poetry run alembic upgrade head`,
`poetry run python -m app.panel` и в другом терминале `poetry run python -m app.main`.
В таком случае в .env укажите реальные адреса и порты доступных сервисов.
