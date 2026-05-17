# Диспетчерский модуль: выездной сервис и ремонт

Веб-приложение на **Django 4.x** с **Bootstrap 5**, **MySQL/MariaDB** и автообновлением статусов заявок через **Fetch API** (опрос JSON-эндпоинтов).

## Требования

- Python 3.10+
- MySQL 8+ или MariaDB 10.5+
- Виртуальное окружение (рекомендуется)

## Установка

```bash
cd repair_service
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Создайте базу данных в MySQL:

```sql
CREATE DATABASE repair_dispatch CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'repair'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON repair_dispatch.* TO 'repair'@'localhost';
FLUSH PRIVILEGES;
```

Скопируйте `.env.example` в `.env` и пропишите `MYSQL_*` и `DJANGO_SECRET_KEY`.

## Миграции и демо-данные

```bash
python manage.py migrate
python manage.py seed_demo
```

Команда `seed_demo` создаёт учётные записи:

| Логин       | Пароль   | Роль          |
|------------|----------|---------------|
| dispatcher | demo123  | Диспетчер     |
| spec1      | demo123  | Специалист    |
| spec2      | demo123  | Специалист    |

## Запуск

```bash
python manage.py runserver
```

- Вход диспетчера: http://127.0.0.1:8000/login/dispatcher/
- Вход специалиста: http://127.0.0.1:8000/login/specialist/
- Админка Django: http://127.0.0.1:8000/admin/ (создайте суперпользователя: `python manage.py createsuperuser`)

## Замечания по модели «Заявка»

Класс Django назван `ServiceRequest`, чтобы не пересекаться с `django.http.HttpRequest`. В интерфейсе везде используется термин «заявка». Для удобства импорта в коде доступен псевдоним `Request = ServiceRequest` в `dispatch.models`.

## Структура API

- `POST /api/change_status/<id>/` — JSON `{"status":"en_route", ...}` (для `completed` добавьте поля отчёта).
- `GET /api/poll/requests/` — снимок статусов открытых заявок (диспетчер, автообновление таблицы).
- `GET /api/request_snapshot/<id>/` — текущий статус заявки (карточка диспетчера).

Передавайте заголовок `X-CSRFToken` (или cookie + `credentials: 'same-origin'`) для POST.

## Фикстуры

Вместо статического JSON с хэшами паролей используется идемпотентная команда `seed_demo` (см. выше). При необходимости выгрузите данные: `python manage.py dumpdata dispatch > backup.json`.
