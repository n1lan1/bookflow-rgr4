# BookFlow — ПІС РГР4
Навчальний проєкт, варіант 10. Оновлено 16.12.2026.

## Что реализовано
- Дашборд РГР3 получает данные через HTTP API, а не из встроенного JSON или SQLite.
- FastAPI выполняет те же десять SQL-запросов из РГР3 на неизменённой базе. 32 книги, 40 синтетических читателей, 320 синтетических выдач; seed 10, контрольная дата 04.12.2026.
- C4 Context и Containers: `docs/c4_*.png` и исходники DOT.
- 14 OpenAPI-путей, включая 10 отдельных аналитических эндпоинтов: спецификации JSON и YAML в docs/.
- Два сервиса Docker Compose: dashboard (Nginx) и api (FastAPI/Uvicorn). Только api получает SQLite в mount :ro; browser обращается к тому же origin через Nginx.
- Фильтрация, ограничение видимых строк, CSV; состояния загрузки и ошибок, защита от запоздалого async-ответа.

## Запуск Docker Compose
В корне проекта:
```bash
docker compose up
```
Открыть http://localhost:8080 . Первое выполнение собирает образы; нужны Docker Engine/Desktop с Compose v2 и интернет для получения образов/пакетов. После изменений кода: `docker compose up --build`. Остановка: Ctrl+C, затем при необходимости `docker compose down`.

API: /api/overview, /api/reports, /api/quality, /api/reports/popular и ещё девять маршрутов по ключам из каталога. OpenAPI: http://localhost:8080/openapi.json ; Swagger UI: http://localhost:8080/docs (интерфейс Swagger может требовать доступ к CDN). Порт API наружу не опубликован.

## Проверенный локальный запуск без Docker
```bash
python -m venv .venv
# активировать .venv способом для своей ОС
pip install -r requirements.txt
python run_local.py
```
http://localhost:8080 — API и тот же HTML обслуживаются одним процессом. Этот режим отличается от двухконтейнерной конфигурации; его успешная проверка не доказывает работу Docker/Nginx.

## Проверки
```bash
pip install -r requirements-test.txt
python -m unittest discover -s tests -v
node tests/test_dashboard.cjs
# Linux/macOS:
PYTHONPATH=. python tests/http_smoke.py
# Windows PowerShell, вместо предыдущей строки:
$env:PYTHONPATH='.'; python tests/http_smoke.py
```
14 backend-тестов: десять SQL-ответов совпадают с РГР3, параметры, пагинация, пустые данные, качество, 422, 503, 404/405, read-only и схема OpenAPI.
10 HTTP-проверок на реальном локальном Uvicorn: скрипт сам создаёт сервер на свободном loopback-порту, делает запросы и останавливает сервер.
10 frontend-проверок: модель DOM и mock API, включая ошибку 503 и гонку ответов. Это не визуальные браузерные проверки.
Повторна перевірка 15–16.12.2026: 14 backend-тестів, 10 frontend-перевірок та 31 HTTP-перевірка на локальному Uvicorn успішні. Результат локальних тестів не підтверджує стан окремих Docker-контейнерів.

## Docker Desktop на Windows
Встанови Node.js 22+ і запусти Docker Desktop. Запусти `Run-RGR4.cmd` або `node verify_compose.cjs`. Скрипт перевіряє Compose, стан двох служб, 31 HTTP-запит і SHA-256 бази. Новий результат зберігається в `results/compose-verification.json`.
16.12.2026 отримано знімки активного проєкту Docker Desktop та працюючого дашборду. Окремі стани служб та повний журнал Compose на знімках не видно.

## Обмеження
- Локальна навчальна система; аутентифікація та RBAC не реалізовані.
- Читачі та видачі синтетичні; реальні метадані книжок отримано з Gutendex.
- Контрольна дата 04.12.2026; для більшої бази потрібна серверна пагінація.
- FastAPI: https://fastapi.tiangolo.com/tutorial/response-model/
- Docker Compose: https://docs.docker.com/compose/how-tos/startup-order/
