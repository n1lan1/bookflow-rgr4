# API BookFlow 1.0.0
OpenAPI 3.1.0 хранится в openapi.json/openapi.yaml и генерируется из реализованных моделей FastAPI. Схемы Row определяют поля и их типы для каждого отчёта, общая обёртка содержит key, title, role, task, decision, as_of, synthetic, columns, total, offset, limit, rows.

| GET путь | Действие / результат SQL | Поля rows |
|---|---|---|
| /api/reports/popular | Рейтинг книг по выдачам | id, title, loans |
| /api/reports/authors | Авторы с 5+ выдачами | id, name, loans, books |
| /api/reports/overdue | Непогашенные просрочки | id, display_name, title, due_on, overdue_days |
| /api/reports/cohorts | Активность групп | cohort, loans, active_readers |
| /api/reports/monthly | Месячная динамика | month, loans |
| /api/reports/long_returns | Средние сроки возврата | id, title, avg_days, returned_loans |
| /api/reports/unused | Книги без выдач | id, title, download_count |
| /api/reports/subjects | Тематики 2+ книг | id, name, books, loans |
| /api/reports/above_average | Читатели активнее среднего | id, display_name, loans |
| /api/reports/late_rate | Процент поздних возвратов | cohort, returned_loans, late_returns, late_percent |
| /api/overview | KPI 32/40/320/70 | books, readers, loans, overdue + as_of, synthetic |
| /api/reports | Каталог вопросов и ролей | key, title, role, task, decision |
| /api/quality | Три проверки качества | checks и violations по каждому ключу |
| /health | Готовность API и чтения БД | status |

## Параметры отчётов
- as_of: дата ISO, по умолчанию 2026-12-04; влияет только на overdue. В /api/overview также определяет overdue KPI.
- q: необязательная подстрока, до 100 символов, нечувствительный к регистру поиск по значениям строки; выполняется после SQL-агрегации, до пагинации.
- limit: целое 1–1000, по умолчанию 1000.
- offset: целое >=0, по умолчанию 0.

total — число отфильтрованных строк до пагинации. Дашборд загружает отчёт через API, затем выполняет интерактивный фильтр на клиенте; его CSV содержит все отфильтрованные строки загруженного ответа, включая скрытые текущим лимитом отображения.

## Коды ответов
200 — успех, включая rows:[] при пустом результате.
422 — неверные параметры (автоматическая схема HTTPValidationError с loc/msg/type).
503 — недоступная или повреждённая БД, ответ {"detail":"Database unavailable"}, внутренний путь/SQL не раскрываются.
404 — неизвестный путь, стандартный ответ {"detail":"Not Found"}.
405 — метод записи к read-only маршруту не поддерживается.

Пример: GET /api/reports/popular?q=Monte%20Cristo&limit=5 → total:1, rows:[{id:1184,title:"The Count of Monte Cristo",loans:15}]. Полный экземпляр ответа доступен непосредственно через API; типы всех полей описаны в спецификации.
