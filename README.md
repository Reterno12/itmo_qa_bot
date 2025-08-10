# ITMO QA Bot

Телеграм‑бот, который отвечает на вопросы об образовательных программах ИТМО и даёт рекомендации по курсам на основе заранее подготовленного контента (парсинг страниц, PDF учебных планов, предобработка и дедупликация).

## Возможности
- Ответы на вопросы на основе контента (Q&A)
- Рекомендации по курсам на основе вашего бэкграунда
- Полный пайплайн подготовки данных: парсинг → скачивание PDF → извлечение таблиц → дедупликация
- Линтинг (ruff), проверка типов (mypy), автотесты (pytest), GitHub Actions

## Технологии
- python-telegram-bot 21+
- OpenAI SDK (chat.completions)
- requests, beautifulsoup4, lxml
- pdfplumber (извлечение таблиц из PDF)
- tiktoken (подсчёт токенов)
- ruff, mypy, pytest, pre-commit

## Структура
```
src/
  bot.py                    # Телеграм-бот (основная логика)
  parsing_clean.py          # Парсинг страниц программ ИТМО → data/parsed/*.md
  download_plan.py          # Скачивание учебных планов (PDF) → data/studyplans
  prepare_study_plans.py    # Извлечение таблиц из PDF → data/prepared/*.txt
  deduplicate.py            # Дедупликация Markdown блоков → data/prepared/*_deduped.md
  utils/
    constants.py            # Пути к каталогам данных
    count_context_len.py    # Подсчёт токенов
    prompts.py              # Текстовые промпты

Makefile                    # Оркестрация: install/prepare/lint/test/run
requirements.txt            # Рантайм зависимости
requirements-dev.txt        # Dev-инструменты (ruff/mypy/pytest и т.д.)
.github/workflows/          # CI: линтеры и тесты
```

## Требования
- Python 3.12
- Токен Telegram‑бота
- OpenAI API ключ
- (Windows) PowerShell или cmd, опционально make

## Переменные окружения (.env)
Создайте файл `.env` в корне репозитория. Минимальный пример:
```
TELEGRAM_BOT_TOKEN=ваш_токен
OPENAI_API_KEY=ваш_api_key
PROXY_URL=                 # опционально; если не используете прокси, оставьте пустым
MODEL_NAME=gpt-4o          # напр.: gpt-4o, gpt-4.1
TOKEN_LIMIT=128000         # целое число; напр.: 128000 для gpt-4o

# опционально: для загрузки PDF учебных планов
STUDY_PLAN_URLS=url1,url2
STUDY_PLAN_NAMES=name1,name2  # длина должна совпадать со STUDY_PLAN_URLS
```
Пояснения:
- TELEGRAM_BOT_TOKEN: токен вашего Telegram‑бота от @BotFather.
- OPENAI_API_KEY: ключ OpenAI.
- PROXY_URL: базовый URL для SDK OpenAI (если используете совместимый прокси/шлюз). Пример: `https://api.openai.com/v1` или адрес прокси.
- MODEL_NAME: целевая модель для chat.completions (например, `gpt-4o`).
- TOKEN_LIMIT: общий лимит токенов для контекста и истории. Подберите под модель (для `gpt-4o` обычно 128000).
- STUDY_PLAN_URLS: список URL PDF’ов учебных планов (через запятую/`;`/`|`/перенос строки — поддерживается автодетект).
- STUDY_PLAN_NAMES: список соответствующих имён файлов без расширения (такая же длина, используются как название выходных файлов в `data/studyplans/` и `data/prepared/`). Разрешены символы `[A-Za-z0-9._-]`.

Каталоги данных:
- `data/parsed`, `data/studyplans`, `data/prepared` — создаются скриптами автоматически при необходимости. Можно удалить/очистить перед новой подготовкой.

Docker:
- Передайте переменные окружения контейнеру через `--env-file .env`.
- Чтобы сохранять результаты вне контейнера, смонтируйте том: `-v ${PWD}/data:/app/data` (PowerShell) или `-v $(pwd)/data:/app/data` (bash).

## Быстрый старт (Windows, PowerShell)
1) Виртуальное окружение и зависимости
```
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
.\venv\Scripts\python -m pip install -U pip
.\venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
```

2) Подготовьте `.env` (см. раздел выше).

3) Подготовка данных
- Минимально (без PDF):
```
.\venv\Scripts\python -m src.parsing_clean
.\venv\Scripts\python -m src.deduplicate
```
- Полный цикл (с PDF):
```
.\venv\Scripts\python -m src.parsing_clean
.\venv\Scripts\python -m src.download_plan
.\venv\Scripts\python -m src.prepare_study_plans
.\venv\Scripts\python -m src.deduplicate
```

4) Запуск бота
```
.\venv\Scripts\python -m src.bot
```

## Makefile (опционально)
Если установлен `make`, можно выполнять задачи одной командой. На Windows передавайте путь к python:
```
make install dev-install prepare run PY=.\venv\Scripts\python.exe
```
Доступные цели:
```
make help
# install, dev-install, parse, download, prepare_plans, dedup, prepare,
# lint, typecheck, test, precommit, run
```

## Проверки качества
```
# Линтинг и автоформатирование
.\venv\Scripts\python -m ruff format .
.\venv\Scripts\python -m ruff check . --fix

# Типы
.\venv\Scripts\python -m mypy src

# Тесты
.\venv\Scripts\python -m pytest -q
```

CI: `.github/workflows/` запускает линтеры и тесты на push/PR.
