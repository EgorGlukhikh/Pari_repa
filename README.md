# Realty MVP Stack

Отдельный каркас для MVP-пайплайна:
- сбор карточек (очередь + worker),
- хранение карточки, фото, сырых данных и контактов,
- верификация номера через звонок (webhook-поток),
- отчеты по гео и фильтрам.

## 1) Запуск

```bash
cp .env.example .env
docker compose up --build
```

Порты по умолчанию:
- API: `http://localhost:8088`
- PostgreSQL: `localhost:5434`
- Redis: `localhost:6380`

## 2) Быстрый smoke test

Поставить задачу на сбор тестовых объявлений:

```bash
curl -X POST http://localhost:8088/jobs/crawl \
  -H "Content-Type: application/json" \
  -d '{"source":"mock","geo":"Москва","limit":10}'
```

Посмотреть объявления:

```bash
curl "http://localhost:8088/listings?city=Москва"
```

Поставить задачу на звонок-верификацию:

```bash
curl -X POST http://localhost:8088/jobs/verify/1
```

Симулировать callback от телефонии с реальным номером:

```bash
curl -X POST http://localhost:8088/webhooks/calls \
  -H "Content-Type: application/json" \
  -d '{
    "call_id":"stub-CHANGE_ME",
    "status":"completed",
    "listing_id":1,
    "real_phone":"+79991234567",
    "transcript":"Алло, по квартире. Спасибо."
  }'
```

Отчет по фильтрам:

```bash
curl "http://localhost:8088/reports/listings?city=Москва&verified_only=true"
```

CSV отчет:

```bash
curl "http://localhost:8088/reports/listings.csv?city=Москва" -o report.csv
```

## 3) Важные endpoint'ы

- `POST /jobs/crawl` - enqueue сбора
- `POST /jobs/refresh/{listing_id}` - enqueue обновления карточки
- `POST /jobs/verify/{listing_id}` - enqueue звонка
- `GET /jobs/{job_id}` - статус фоновой задачи
- `POST /ingest/listing` - прямой ingest одной карточки
- `POST /ingest/listings/bulk` - прямой ingest пачки
- `POST /webhooks/calls` - callback от провайдера телефонии
- `GET /reports/listings` - JSON-отчет
- `GET /reports/listings.csv` - CSV-отчет

## 4) Как расширять под реальные сайты

1. Добавить адаптер источника в `app/adapters/`.
2. В `fetch_listings()` сделать обход list -> detail (Playwright/Selenium/API).
3. В `fetch_listing()` обновлять конкретную карточку.
4. Подключить адаптер в `app/adapters/factory.py`.
5. На выходе адаптера отдавать словари, которые нормализуются через `app/parser.py`.

## 5) Railway (web + worker)

1. Создать проект Railway и привязать репозиторий.
2. Добавить в проект плагины `PostgreSQL` и `Redis`.
3. Создать сервис `api` из этого репозитория.
4. Для `api` выставить переменные:
- `DATABASE_URL=${{Postgres.DATABASE_URL}}`
- `REDIS_URL=${{Redis.REDIS_URL}}`
- `CALL_PROVIDER=stub`
- `CALLER_ID=+10000000000`
- `RQ_QUEUE=default`
5. Создать второй сервис `worker` из того же репозитория.
6. Для `worker` задать Start Command: `python -m app.worker`.
7. Для `worker` выставить те же переменные окружения, что и у `api`.

Примечания:
- `railway.toml` уже настроен для web-процесса (`/health` как healthcheck).
- `Procfile` содержит оба процесса: `web` и `worker`.
