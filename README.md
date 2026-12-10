# Blogtron — Telegram Blog Bot

[![CI](https://github.com/skislyakow/blogtron/actions/workflows/ci.yml/badge.svg)](https://github.com/skislyakow/blogtron/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009485?logo=fastapi&logoColor=white)
![python-telegram-bot](https://img.shields.io/badge/python--telegram--bot-22.1-2AABEE?logo=telegram&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![JWT](https://img.shields.io/badge/Auth-JWT-000000?logo=jsonwebtokens&logoColor=white)
![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)

Небольшой учебный проект: **FastAPI-админка** для управления постами блога и **Telegram-бот**, который эти посты показывает. Бот не хранит собственную копию данных — он запрашивает их напрямую у API, поэтому всегда отображает актуальное состояние блога.

## Возможности

### API (админка)

- CRUD-операции для постов:
  - `POST /posts/` — создать пост (нужен токен);
  - `GET /posts/` — список постов (сначала новые);
  - `GET /posts/{post_id}` — пост по ID;
  - `PUT /posts/{post_id}` — обновить заголовок и/или текст (нужен токен);
  - `DELETE /posts/{post_id}` — удалить пост (нужен токен).
- Аутентификация через JWT (Bearer-токен), получение токена: `POST /token`.
- Глобальные обработчики ошибок: валидация (422), HTTP-ошибки и непредвиденные исключения (500).
- Автоматическая документация: Swagger UI (`/docs`) и ReDoc (`/redoc`).
- Служебный эндпоинт `GET /health` для проверки работоспособности.

### Telegram-бот

- `/start` — приветствие; `/help` — список команд; `/posts` — список постов.
- Постраничный вывод постов (по 8 на страницу) с кнопками навигации.
- Нажатие на заголовок открывает полный текст поста и дату создания в UTC.
- Если пост удалён, бот корректно обрабатывает 404 и предлагает вернуться к списку.
- Ошибки API и сети превращаются в понятные сообщения пользователю; HTML в постах экранируется.

## Как синхронизируются данные

FastAPI — единый источник истины: посты хранятся в SQLite. Бот делает асинхронные HTTP GET-запросы к `/posts/` и `/posts/{post_id}` и не кеширует ответы. Так изменения, сделанные через админку, сразу видны в боте, а для синхронизации не нужны очереди сообщений или вебхуки.

```
Telegram ──▶ бот ──HTTP GET──▶ FastAPI ──▶ SQLite
                                  ▲
                            CRUD через /docs
```

## Структура проекта

```text
.
├── app/
│   ├── auth.py        # JWT, хеширование паролей, зависимости FastAPI
│   ├── crud.py        # асинхронные операции с постами
│   ├── database.py    # подключение к БД и создание таблиц
│   ├── models.py      # описание таблицы posts (SQLAlchemy Core)
│   └── schemas.py     # Pydantic-схемы запросов и ответов
├── bot/
│   └── main.py        # Telegram-бот (python-telegram-bot)
├── tests/
│   ├── conftest.py    # тестовая БД и клиент API
│   ├── test_api.py    # тесты API и аутентификации
│   └── test_bot.py    # тесты клавиатуры и форматирования поста
├── .env.template      # шаблон переменных окружения
├── main.py            # приложение FastAPI и обработчики ошибок
├── pytest.ini
├── requirements.txt   # runtime-зависимости
└── requirements-dev.txt  # зависимости для разработки и тестов
```

## Технологии

Python 3.9+, FastAPI, Pydantic v2, SQLAlchemy Core, `databases` + `aiosqlite`, SQLite, `python-jose` (JWT), `passlib[bcrypt]`, `python-telegram-bot`, `httpx`, `python-dotenv`. Для разработки: `pytest`, `pytest-asyncio`, `black`, `isort`, GitHub Actions.

## Быстрый старт

### 1. Клонирование и окружение

```bash
git clone https://github.com/skislyakow/blogtron.git
cd blogtron
python -m venv .venv
```

Активация окружения:

```bash
# Windows (PowerShell)
.\.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

Установка зависимостей:

```bash
pip install -r requirements.txt
```

### 2. Переменные окружения

Скопируйте `.env.template` в `.env` и заполните значения:

```bash
cp .env.template .env   # Windows: скопируйте файл вручную
```

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `BOT_TOKEN` | — | токен бота от [@BotFather](https://t.me/BotFather), обязателен для запуска бота |
| `SECRET_KEY` | — | секрет для подписи JWT, обязателен для запуска API |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | время жизни access-токена в минутах |
| `DATABASE_URL` | `sqlite:///./blog.db` | путь к базе SQLite |
| `API_BASE_URL` | `http://localhost:8000` | адрес API для бота |
| `API_TIMEOUT` | `10` | таймаут HTTP-запросов бота, секунды |
| `ADMIN_USERNAME` | `admin` | имя пользователя для получения токена |
| `ADMIN_PASSWORD` | `securepassword` | пароль по умолчанию (только для тестового задания) |

Пример `.env`:

```ini
BOT_TOKEN=ваш_токен_от_BotFather
SECRET_KEY=длинная_случайная_строка
DATABASE_URL=sqlite:///./blog.db
```

> Файл `blog.db` и `.env` не хранятся в репозитории: база создаётся автоматически при первом запуске API.

Алгоритм подписи JWT (`HS256`) задан в коде и не выносится в env: это часть формата токена, и его изменение через конфиг может ослабить проверку. Для реального использования обязательно замените демо-учётные данные `admin` / `securepassword` на свои через `ADMIN_USERNAME` / `ADMIN_PASSWORD`.

### 3. Запуск

Терминал 1 — API (http://localhost:8000):

```bash
python main.py
```

Терминал 2 — бот:

```bash
python bot/main.py
```

### 4. Проверка работы

Получить токен:

```bash
curl -X POST http://localhost:8000/token \
  -d "username=admin&password=securepassword"
```

Создать пост с полученным токеном:

```bash
curl -X POST http://localhost:8000/posts/ \
  -H "Authorization: Bearer ВАШ_ТОКЕН" \
  -H "Content-Type: application/json" \
  -d '{"title":"Мой первый пост","text":"Привет из API!"}'
```

После этого откройте бота в Telegram, отправьте `/posts` и нажмите на заголовок поста. Документация API доступна по адресам `/docs` и `/redoc`. Для проверки обработки ошибок остановите API и отправьте боту `/posts`.

## Разработка

Установка инструментов разработки и запуск тестов:

```bash
pip install -r requirements-dev.txt
pytest -q
```

Проверка форматирования и сортировки импортов:

```bash
black --check .
isort --check-only .
```

При pushe в `main` и pull request'ах эти же проверки выполняются в GitHub Actions.
