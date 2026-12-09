# AI Compass — Твоё пространство роста

Десктопное приложение на Python 3.11+ (PySide6) с хранением данных в PostgreSQL (`psycopg` v3), выполненное в стиле Liquid Glass с поддержкой русского и казахского (қазақша) языков, светлой и тёмной тем.

## Требования

- Python **3.11** или новее
- PostgreSQL **14+**

## 1. Установка PostgreSQL и создание базы данных

### macOS (Homebrew)
```bash
brew install postgresql@16
brew services start postgresql@16
createdb ai_compass
```

### Ubuntu / Debian
```bash
sudo apt update
sudo apt install -y postgresql postgresql-contrib
sudo systemctl enable --now postgresql
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'postgres';"
sudo -u postgres createdb ai_compass
```

### Windows
1. Скачайте и установите PostgreSQL с официального сайта `https://www.postgresql.org/download/windows/`.
2. Откройте `pgAdmin` или `SQL Shell (psql)` и выполните:
```sql
CREATE DATABASE ai_compass;
```

При необходимости вы можете применить схему вручную (`psql -d ai_compass -f schema.sql`), но приложение **само создаст все необходимые таблицы при первом запуске**.

## 2. Настройка окружения и установка зависимостей

```bash
python3 -m venv .venv
# Активация на Linux/macOS:
source .venv/bin/activate
# Активация на Windows (PowerShell):
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

## 3. Строка подключения DATABASE_URL

По умолчанию используется:
```text
postgres://postgres@localhost:5432/ai_compass
```

Если у вашего пользователя PostgreSQL задан пароль или другой хост/порт, установите переменную окружения `DATABASE_URL`:

```bash
# Linux/macOS
export DATABASE_URL="postgres://postgres:postgres@localhost:5432/ai_compass"

# Windows PowerShell
$env:DATABASE_URL="postgres://postgres:postgres@localhost:5432/ai_compass"
```

## 4. Запуск приложения

```bash
python main.py
```

## 5. Запуск модульных тестов

```bash
python -m unittest discover -s tests
```

## 6. Вход через Google и подтверждение почты

Поддерживаются два способа: Google и почта с 6-значным кодом.

### Google
1. https://console.cloud.google.com/apis/credentials → **Create credentials** → **OAuth client ID** → тип **Desktop app**.
2. Скопируйте `GOOGLE_CLIENT_ID` и `GOOGLE_CLIENT_SECRET` в `.env`.
3. Redirect URI регистрировать не нужно: приложение поднимает локальный сервер на `http://127.0.0.1:<случайный порт>/oauth2callback`.

### Код на почту
После заполнения формы регистрации на почту уходит 6-значный код (действует 10 минут, 5 попыток ввода). Частоту отправки ограничивает сервер: не чаще одного кода в 45 секунд и не больше 5 в час.

```bash
cp .env.example .env
```

Пример для Gmail (нужны 2FA и «Пароль приложения»):

```text
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USER=you@gmail.com
SMTP_PASSWORD=app-password
SMTP_FROM=AI Compass <you@gmail.com>
```

Подойдёт любой SMTP-провайдер (Resend, Mailgun, SendGrid и т. п.). Коды хранятся в БД только как HMAC-хеш; секрет задаётся в `AI_COMPASS_SECRET`. Файл `.env` читается при старте приложения и не должен попадать в git.
