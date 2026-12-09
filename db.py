"""Модуль работы с PostgreSQL через psycopg v3 и фонового выполнения запросов."""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import math
import os
import secrets
import traceback
from typing import Any, Callable

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from auth import (
    generate_session_token,
    hash_password,
    verify_password,
)
from compass_planner import (
    build_personalized_daily_task,
    build_weekly_plan,
    compute_diary_stats,
    current_week_start,
    pick_replacement_weekly_item,
)
from test_engine import get_test_questions, synthesize_inner_compass
from activity_service import ACTIVITY_SCHEMA_VERSION

try:
    from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
except ImportError:  # Запасной вариант для модульных тестов без GUI
    class QObject:  # type: ignore[no-redef]
        def __init__(self, parent: Any = None) -> None:
            pass

    class QRunnable:  # type: ignore[no-redef]
        def setAutoDelete(self, _flag: bool) -> None:
            pass

    class QThreadPool:  # type: ignore[no-redef]
        @staticmethod
        def globalInstance() -> "QThreadPool":
            return QThreadPool()

        def start(self, runnable: Any) -> None:
            runnable.run()

    class _DummySignal:
        def emit(self, *_args: Any, **_kwargs: Any) -> None:
            pass

        def connect(self, *_args: Any, **_kwargs: Any) -> None:
            pass

    def Signal(*_args: Any, **_kwargs: Any) -> _DummySignal:  # type: ignore[no-redef]
        return _DummySignal()


DEFAULT_DATABASE_URL = "postgres://postgres@localhost:5432/ai_compass"
EMAIL_CODE_TTL_MINUTES = 10
EMAIL_CODE_MAX_ATTEMPTS = 5
EMAIL_CODE_COOLDOWN_SECONDS = 45
EMAIL_CODE_HOURLY_LIMIT = 5


def _email_code_secret() -> bytes:
    """Секрет для хеширования кодов подтверждения (без него коды были бы видны в БД)."""
    return (os.environ.get("AI_COMPASS_SECRET") or "ai-compass-local-secret").encode("utf-8")


def _hash_email_code(email: str, code: str) -> str:
    """HMAC-SHA256 от пары «почта + код»."""
    message = f"{email.strip().lower()}:{code.strip()}".encode("utf-8")
    return hmac.new(_email_code_secret(), message, hashlib.sha256).hexdigest()

# Схема таблиц, идентичная schema.sql, для автосоздания при первом запуске
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    bio TEXT NOT NULL DEFAULT '',
    research_goal TEXT NOT NULL DEFAULT '',
    role_badge_ru VARCHAR(100) NOT NULL DEFAULT 'Исследовательница',
    role_badge_kk VARCHAR(100) NOT NULL DEFAULT 'Зерттеуші',
    language VARCHAR(8) NOT NULL DEFAULT 'ru',
    timezone VARCHAR(64) NOT NULL DEFAULT 'Москва · UTC+3',
    theme_mode VARCHAR(16) NOT NULL DEFAULT 'light',
    mentor_style VARCHAR(16) NOT NULL DEFAULT 'soft',
    personal_insights BOOLEAN NOT NULL DEFAULT TRUE,
    reminders_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    notify_time VARCHAR(8) NOT NULL DEFAULT '20:00',
    notify_daily_task BOOLEAN NOT NULL DEFAULT FALSE,
    notify_diary_time BOOLEAN NOT NULL DEFAULT FALSE,
    notify_news BOOLEAN NOT NULL DEFAULT FALSE,
    reduce_animations BOOLEAN NOT NULL DEFAULT FALSE,
    onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    onboarding_skipped BOOLEAN NOT NULL DEFAULT FALSE,
    onboarding_goal VARCHAR(64) NOT NULL DEFAULT '',
    remember_session BOOLEAN NOT NULL DEFAULT TRUE,
    daily_pace_minutes INTEGER NOT NULL DEFAULT 15,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sessions (
    token VARCHAR(128) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '30 days')
);

CREATE TABLE IF NOT EXISTS interests (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    slug VARCHAR(80) NOT NULL,
    title_ru VARCHAR(160) NOT NULL,
    title_kk VARCHAR(160) NOT NULL,
    desc_ru TEXT NOT NULL,
    desc_kk TEXT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'new',
    is_saved BOOLEAN NOT NULL DEFAULT FALSE,
    level_key VARCHAR(24) NOT NULL DEFAULT 'exploring',
    progress_current INTEGER NOT NULL DEFAULT 1,
    progress_total INTEGER NOT NULL DEFAULT 5,
    experiments_count INTEGER NOT NULL DEFAULT 3,
    icon_key VARCHAR(32) NOT NULL DEFAULT 'globe',
    accent_color VARCHAR(16) NOT NULL DEFAULT 'mint',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tests (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    slug VARCHAR(80) NOT NULL,
    title_ru VARCHAR(200) NOT NULL,
    title_kk VARCHAR(200) NOT NULL,
    desc_ru TEXT NOT NULL DEFAULT '',
    desc_kk TEXT NOT NULL DEFAULT '',
    questions_count INTEGER NOT NULL DEFAULT 10,
    duration_minutes INTEGER NOT NULL DEFAULT 5,
    status VARCHAR(24) NOT NULL DEFAULT 'not_started',
    current_question INTEGER NOT NULL DEFAULT 0,
    answers_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    result_summary_ru TEXT NOT NULL DEFAULT '',
    result_summary_kk TEXT NOT NULL DEFAULT '',
    icon_key VARCHAR(32) NOT NULL DEFAULT 'sparkle',
    accent_color VARCHAR(16) NOT NULL DEFAULT 'mint',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS diary_entries (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    entry_date DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    mood_key VARCHAR(32) NOT NULL DEFAULT 'inspiration',
    interest_slug VARCHAR(80) NOT NULL DEFAULT 'languages',
    interest_tag_ru VARCHAR(120) NOT NULL DEFAULT 'Языки и общение',
    interest_tag_kk VARCHAR(120) NOT NULL DEFAULT 'Тілдер және қарым-қатынас'
);

CREATE TABLE IF NOT EXISTS daily_tasks (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    task_date DATE NOT NULL DEFAULT CURRENT_DATE,
    interest_slug VARCHAR(80) NOT NULL DEFAULT '',
    title_ru VARCHAR(255) NOT NULL,
    title_kk VARCHAR(255) NOT NULL,
    desc_ru TEXT NOT NULL,
    desc_kk TEXT NOT NULL,
    reason_ru TEXT NOT NULL DEFAULT '',
    reason_kk TEXT NOT NULL DEFAULT '',
    duration_minutes INTEGER NOT NULL DEFAULT 15,
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    UNIQUE (user_id, task_date)
);

CREATE TABLE IF NOT EXISTS weekly_plan_items (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    week_start DATE NOT NULL,
    action_key VARCHAR(120) NOT NULL,
    interest_slug VARCHAR(80) NOT NULL DEFAULT '',
    title_ru VARCHAR(255) NOT NULL,
    title_kk VARCHAR(255) NOT NULL,
    desc_ru TEXT NOT NULL DEFAULT '',
    desc_kk TEXT NOT NULL DEFAULT '',
    reason_ru TEXT NOT NULL DEFAULT '',
    reason_kk TEXT NOT NULL DEFAULT '',
    duration_minutes INTEGER NOT NULL DEFAULT 10,
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    position INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, week_start, action_key)
);

CREATE TABLE IF NOT EXISTS experiment_notes (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    daily_task_id INTEGER REFERENCES daily_tasks(id) ON DELETE SET NULL,
    weekly_item_id INTEGER REFERENCES weekly_plan_items(id) ON DELETE SET NULL,
    interest_slug VARCHAR(80) NOT NULL DEFAULT '',
    liked_text TEXT NOT NULL DEFAULT '',
    want_more BOOLEAN,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS support_requests (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS email_verification_codes (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    code_hash TEXT NOT NULL,
    purpose VARCHAR(32) NOT NULL DEFAULT 'signup',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_email_codes_lookup
    ON email_verification_codes (LOWER(email), purpose);

ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub VARCHAR(64);
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE users ADD COLUMN IF NOT EXISTS reminders_enabled BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS notify_time VARCHAR(8) NOT NULL DEFAULT '20:00';
ALTER TABLE users ADD COLUMN IF NOT EXISTS reduce_animations BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarding_skipped BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarding_goal VARCHAR(64) NOT NULL DEFAULT '';

ALTER TABLE daily_tasks ADD COLUMN IF NOT EXISTS interest_slug VARCHAR(80) NOT NULL DEFAULT '';
ALTER TABLE daily_tasks ADD COLUMN IF NOT EXISTS reason_ru TEXT NOT NULL DEFAULT '';
ALTER TABLE daily_tasks ADD COLUMN IF NOT EXISTS reason_kk TEXT NOT NULL DEFAULT '';

-- Единый append-only журнал активности (см. activity_service.py)
CREATE TABLE IF NOT EXISTS activity_events (
    id UUID PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type VARCHAR(16) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    local_date DATE NOT NULL,
    ref_id VARCHAR(128),
    title VARCHAR(255),
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    schema_version SMALLINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_activity_user_date
    ON activity_events (user_id, local_date);
CREATE INDEX IF NOT EXISTS idx_activity_user_type_date
    ON activity_events (user_id, type, local_date);

CREATE TABLE IF NOT EXISTS activity_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class EmailAlreadyExistsError(Exception):
    """Исключение при попытке регистрации с уже занятым email."""


class InvalidCredentialsError(Exception):
    """Исключение при неверном email или пароле."""


class InvalidVerificationCodeError(Exception):
    """Код подтверждения почты неверный или истёк."""


class EmailCodeCooldownError(Exception):
    """Код запрошен слишком недавно: повтор возможен через retry_after секунд."""

    def __init__(self, retry_after: int) -> None:
        self.retry_after = max(0, int(retry_after))
        super().__init__(f"code_cooldown:{self.retry_after}")


class EmailCodeRateLimitError(Exception):
    """Исчерпан часовой лимит отправок кодов на эту почту."""

    def __init__(self) -> None:
        super().__init__("code_rate_limited")


class _WorkerSignals(QObject):
    finished = Signal(object)
    error = Signal(str)


class _DbRunnable(QRunnable):
    """Задача для выполнения функции БД в пуле потоков QThreadPool."""

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = _WorkerSignals()

    def run(self) -> None:
        try:
            result = self.fn(*self.args, **self.kwargs)
            self.signals.finished.emit(result)
        except Exception as exc:
            msg = str(exc) or traceback.format_exc()
            self.signals.error.emit(msg)


class DbTaskRunner(QObject):
    """Удобный диспетчер фоновых запросов к БД без блокировки UI-потока."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._active_signals: list[_WorkerSignals] = []

    def run(
        self,
        fn: Callable[..., Any],
        *args: Any,
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        **kwargs: Any,
    ) -> None:
        runnable = _DbRunnable(fn, *args, **kwargs)
        signals = runnable.signals
        self._active_signals.append(signals)

        def _cleanup() -> None:
            if signals in self._active_signals:
                self._active_signals.remove(signals)

        if on_success is not None:
            signals.finished.connect(on_success)
        if on_error is not None:
            signals.error.connect(on_error)
        signals.finished.connect(lambda _res: _cleanup())
        signals.error.connect(lambda _err: _cleanup())
        self._pool.start(runnable)


class DatabaseService:
    """Сервис работы с PostgreSQL для AI Compass (только параметризованные запросы)."""

    def __init__(self, dsn: str | None = None) -> None:
        self.dsn = dsn or os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL

    def _connect(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=6)

    def ensure_schema(self) -> None:
        """Создаёт таблицы в базе данных при первом запуске."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(SCHEMA_SQL)
                self._migrate_activity_schema(cur)
            conn.commit()

    @staticmethod
    def _migrate_activity_schema(cur: Any) -> None:
        """Простой хук миграций журнала активности (версия в activity_meta).

        Базовая таблица создаётся в SCHEMA_SQL; здесь фиксируется версия и, при
        необходимости, выполняются шаги для будущих версий.
        """
        cur.execute(
            "CREATE TABLE IF NOT EXISTS activity_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        cur.execute("SELECT value FROM activity_meta WHERE key = 'schema_version'")
        row = cur.fetchone()
        try:
            current = int(str(row["value"])) if row else 0
        except (KeyError, TypeError, ValueError):
            current = 0
        if current >= ACTIVITY_SCHEMA_VERSION:
            return
        # v1 — базовая схема уже создана выше, дополнительных шагов нет.
        cur.execute(
            """
            INSERT INTO activity_meta (key, value) VALUES ('schema_version', %s)
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
            """,
            (str(ACTIVITY_SCHEMA_VERSION),),
        )

    def register_user(
        self,
        name: str,
        email: str,
        password: str,
        language: str = "ru",
    ) -> dict[str, Any]:
        """Регистрирует нового пользователя, создаёт стартовые данные и сессию."""
        clean_name = name.strip()
        clean_email = email.strip().lower()
        pw_hash = hash_password(password)
        lang = language if language in {"ru", "kk"} else "ru"

        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM users WHERE LOWER(email) = %s",
                    (clean_email,),
                )
                if cur.fetchone() is not None:
                    raise EmailAlreadyExistsError("email_taken")

                cur.execute(
                    """
                    INSERT INTO users (
                        name, email, password_hash, bio, language,
                        reminders_enabled, notify_daily_task, notify_diary_time, notify_news,
                        onboarding_completed, onboarding_skipped, email_verified
                    )
                    VALUES (%s, %s, %s, %s, %s, FALSE, FALSE, FALSE, FALSE, FALSE, FALSE, TRUE)
                    RETURNING *
                    """,
                    (
                        clean_name,
                        clean_email,
                        pw_hash,
                        "Узнаю мир, чтобы лучше понимать себя."
                        if lang == "ru"
                        else "Өзімді жақсырақ түсіну үшін әлемді танып жүрмін.",
                        lang,
                    ),
                )
                user = dict(cur.fetchone() or {})
                user_id = int(user["id"])

                self._seed_starter_data(cur, user_id, lang)

                token = generate_session_token()
                cur.execute(
                    "INSERT INTO sessions (token, user_id) VALUES (%s, %s)",
                    (token, user_id),
                )
            conn.commit()

        user.pop("password_hash", None)
        return {"user": user, "token": token}

    def authenticate_user(
        self,
        email: str,
        password: str,
        remember_session: bool = True,
    ) -> dict[str, Any]:
        """Проверяет логин и пароль, при успехе возвращает пользователя и токен."""
        clean_email = email.strip().lower()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM users WHERE LOWER(email) = %s",
                    (clean_email,),
                )
                row = cur.fetchone()
                if row is None or not verify_password(password, row["password_hash"]):
                    raise InvalidCredentialsError("login_failed")

                user = dict(row)
                user_id = int(user["id"])
                cur.execute(
                    "UPDATE users SET remember_session = %s WHERE id = %s",
                    (remember_session, user_id),
                )
                user["remember_session"] = remember_session
                self._ensure_daily_task(cur, user_id)

                token: str | None = None
                if remember_session:
                    token = generate_session_token()
                    cur.execute(
                        "INSERT INTO sessions (token, user_id) VALUES (%s, %s)",
                        (token, user_id),
                    )
            conn.commit()

        user.pop("password_hash", None)
        return {"user": user, "token": token}

    def restore_session(self, token: str) -> dict[str, Any] | None:
        """Восстанавливает пользователя по сохранённому токену сессии."""
        if not token:
            return None
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.*
                    FROM sessions s
                    JOIN users u ON u.id = s.user_id
                    WHERE s.token = %s AND s.expires_at > NOW()
                    """,
                    (token,),
                )
                row = cur.fetchone()
                if row is None:
                    return None
                user = dict(row)
                self._ensure_daily_task(cur, int(user["id"]))
            conn.commit()
        user.pop("password_hash", None)
        return user

    def logout_session(self, token: str | None) -> None:
        """Удаляет токен сессии из базы данных."""
        if not token:
            return
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sessions WHERE token = %s", (token,))
            conn.commit()

    # --- Подтверждение почты и вход через Google ---

    def email_exists(self, email: str) -> bool:
        """Проверяет, зарегистрирована ли уже такая почта."""
        clean_email = email.strip().lower()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM users WHERE LOWER(email) = %s", (clean_email,))
                return cur.fetchone() is not None

    @staticmethod
    def _check_code_rate(
        cur: Any, email: str, purpose: str, cooldown_seconds: int
    ) -> None:
        """Не даёт запрашивать коды чаще лимита — проверка живёт в БД, а не в UI."""
        cur.execute(
            """
            SELECT COALESCE(EXTRACT(EPOCH FROM (NOW() - MAX(created_at))), 1e6) AS age_seconds,
                   COUNT(*) AS sent_last_hour
            FROM email_verification_codes
            WHERE LOWER(email) = %s AND purpose = %s
              AND created_at > NOW() - INTERVAL '1 hour'
            """,
            (email, purpose),
        )
        row = cur.fetchone() or {}
        age = float(row.get("age_seconds") or 0)
        if age < float(cooldown_seconds):
            raise EmailCodeCooldownError(math.ceil(float(cooldown_seconds) - age))
        if int(row.get("sent_last_hour") or 0) >= EMAIL_CODE_HOURLY_LIMIT:
            raise EmailCodeRateLimitError()

    def issue_email_code(
        self,
        email: str,
        purpose: str = "signup",
        ttl_minutes: int = EMAIL_CODE_TTL_MINUTES,
        cooldown_seconds: int = EMAIL_CODE_COOLDOWN_SECONDS,
    ) -> str:
        """Создаёт новый 6-значный код и возвращает его (в БД хранится только хеш).

        Частоту отправок ограничивает сама БД: не чаще одного кода в
        cooldown_seconds и не больше EMAIL_CODE_HOURLY_LIMIT за час.
        """
        clean_email = email.strip().lower()
        code = f"{secrets.randbelow(1_000_000):06d}"
        with self._connect() as conn:
            with conn.cursor() as cur:
                # Блокировка на почту: одновременные запросы не обойдут лимиты
                cur.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))",
                    (f"email_code:{clean_email}",),
                )
                self._check_code_rate(cur, clean_email, purpose, cooldown_seconds)
                # Старые неиспользованные коды для этой почты больше не нужны
                cur.execute(
                    """
                    DELETE FROM email_verification_codes
                    WHERE LOWER(email) = %s AND purpose = %s AND consumed_at IS NULL
                    """,
                    (clean_email, purpose),
                )
                cur.execute(
                    """
                    INSERT INTO email_verification_codes (email, code_hash, purpose, expires_at)
                    VALUES (%s, %s, %s, NOW() + make_interval(mins => %s))
                    """,
                    (clean_email, _hash_email_code(clean_email, code), purpose, int(ttl_minutes)),
                )
            conn.commit()
        return code

    def verify_email_code(
        self,
        email: str,
        code: str,
        purpose: str = "signup",
        max_attempts: int = EMAIL_CODE_MAX_ATTEMPTS,
    ) -> bool:
        """Проверяет код и «съедает» его при успехе. Ограничивает число попыток."""
        clean_email = email.strip().lower()
        entered = "".join(ch for ch in str(code) if ch.isdigit())
        if len(entered) != 6:
            return False

        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, code_hash, attempts
                    FROM email_verification_codes
                    WHERE LOWER(email) = %s AND purpose = %s
                      AND consumed_at IS NULL AND expires_at > NOW()
                    ORDER BY id DESC
                    LIMIT 1
                    """,
                    (clean_email, purpose),
                )
                row = cur.fetchone()
                if row is None:
                    return False
                if int(row["attempts"]) >= int(max_attempts):
                    return False

                cur.execute(
                    "UPDATE email_verification_codes SET attempts = attempts + 1 WHERE id = %s",
                    (row["id"],),
                )
                if not hmac.compare_digest(str(row["code_hash"]), _hash_email_code(clean_email, entered)):
                    conn.commit()
                    return False

                cur.execute(
                    "UPDATE email_verification_codes SET consumed_at = NOW() WHERE id = %s",
                    (row["id"],),
                )
            conn.commit()
        return True

    def login_with_google(self, email: str, name: str, google_sub: str) -> dict[str, Any]:
        """Входит или регистрирует пользователя по подтверждённой почте Google."""
        clean_email = email.strip().lower()
        clean_sub = (google_sub or "").strip()
        clean_name = (name or "").strip() or clean_email.split("@")[0]

        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM users WHERE LOWER(email) = %s", (clean_email,))
                row = cur.fetchone()
                if row is not None:
                    user = dict(row)
                    user_id = int(user["id"])
                    cur.execute(
                        """
                        UPDATE users
                        SET google_sub = COALESCE(NULLIF(google_sub, ''), %s),
                            email_verified = TRUE
                        WHERE id = %s
                        """,
                        (clean_sub, user_id),
                    )
                    user["google_sub"] = user.get("google_sub") or clean_sub
                    user["email_verified"] = True
                else:
                    # Случайный пароль: вход возможен только через Google,
                    # пока пользователь не задаст пароль в настройках.
                    placeholder_hash = hash_password(secrets.token_urlsafe(32))
                    cur.execute(
                        """
                        INSERT INTO users (
                            name, email, password_hash, bio, language,
                            google_sub, email_verified
                        )
                        VALUES (%s, %s, %s, %s, 'ru', %s, TRUE)
                        RETURNING *
                        """,
                        (
                            clean_name,
                            clean_email,
                            placeholder_hash,
                            "Узнаю мир, чтобы лучше понимать себя.",
                            clean_sub,
                        ),
                    )
                    user = dict(cur.fetchone() or {})
                    user_id = int(user["id"])
                    self._seed_starter_data(cur, user_id, "ru")

                self._ensure_daily_task(cur, user_id)
                token = generate_session_token()
                cur.execute(
                    "INSERT INTO sessions (token, user_id) VALUES (%s, %s)",
                    (token, user_id),
                )
            conn.commit()

        user.pop("password_hash", None)
        return {"user": user, "token": token}

    def _seed_starter_data(
        self,
        cur: psycopg.Cursor[dict[str, Any]],
        user_id: int,
        lang: str,
    ) -> None:
        """Заполняет начальные интересы, тесты, записи дневника и задание дня."""
        starter_interests = [
            (
                "languages",
                "Языки и общение",
                "Тілдер және қарым-қатынас",
                "Находи общий язык с людьми и открывай новые культуры.",
                "Адамдармен ортақ тіл тауып, жаңа мәдениеттерді аш.",
                "in_progress",
                False,
                "high",
                2,
                5,
                5,
                "globe",
                "mint",
            ),
            (
                "travel",
                "Путешествия",
                "Саяхат",
                "Исследуй новые места, маршруты и способы смотреть на мир.",
                "Жаңа орындарды, бағыттарды және әлемге көзқарасты зертте.",
                "in_progress",
                False,
                "high",
                1,
                4,
                4,
                "map",
                "yellow",
            ),
            (
                "cars",
                "Автомобили",
                "Автокөліктер",
                "Узнай, что тебя привлекает: дизайн, технологии или свобода.",
                "Сені не баурайтынын біл: дизайн, технология немесе еркіндік.",
                "new",
                False,
                "exploring",
                1,
                5,
                3,
                "car",
                "teal",
            ),
            (
                "style",
                "Одежда и стиль",
                "Киім және стиль",
                "Выражай себя через образы, цвета и маленькие детали.",
                "Образдар, түстер және шағын детальдар арқылы өзіңді көрсет.",
                "saved",
                True,
                "growing",
                2,
                4,
                3,
                "shirt",
                "lavender",
            ),
            (
                "learning",
                "Обучение",
                "Оқу және даму",
                "Найди свой способ узнавать новое и превращать знания в опыт.",
                "Жаңа нәрсені үйренудің және білімді тәжірибеге айналдырудың өз жолын тап.",
                "in_progress",
                False,
                "high",
                4,
                6,
                6,
                "book",
                "indigo",
            ),
            (
                "content",
                "Создание контента",
                "Контент жасау",
                "Попробуй рассказывать истории через фото, видео и тексты.",
                "Фото, видео және мәтін арқылы оқиға баяндап көр.",
                "new",
                False,
                "exploring",
                1,
                5,
                4,
                "camera",
                "peach",
            ),
        ]

        for item in starter_interests:
            cur.execute(
                """
                INSERT INTO interests (
                    user_id, slug, title_ru, title_kk, desc_ru, desc_kk,
                    status, is_saved, level_key, progress_current, progress_total,
                    experiments_count, icon_key, accent_color
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (user_id, *item),
            )

        starter_tests = [
            (
                "discover_interests",
                "Познай свои интересы",
                "Қызығушылықтарыңды таны",
                "Поможет заметить темы, к которым естественно тянется внимание.",
                "Назарың табиғи түрде ауатын тақырыптарды байқауға көмектеседі.",
                7,
                5,
                "in_progress",
                1,
                Jsonb({"0": 0}),
                "",
                "",
                "sparkle",
                "mint",
            ),
            (
                "what_gives_energy",
                "Что даёт тебе энергию?",
                "Саған не қуат береді?",
                "Определи ситуации, после которых появляется внутренний ресурс.",
                "Ішкі қуатыңды арттыратын жағдайларды анықта.",
                6,
                4,
                "not_started",
                0,
                Jsonb({}),
                "",
                "",
                "lightning",
                "yellow",
            ),
            (
                "important_values",
                "Какие ценности для тебя важны?",
                "Сен үшін қандай құндылықтар маңызды?",
                "Подскажет твои ключевые опоры при выборе пути.",
                "Жол таңдаудағы негізгі тіректеріңді көрсетеді.",
                7,
                5,
                "completed",
                6,
                Jsonb({"0": 0, "1": 4, "2": 0, "3": [0, 1, 2], "4": 0, "5": 0, "6": [0, 1]}),
                "Открыватель горизонтов: тебя зажигает новизна, живые впечатления и возможность видеть мир шире привычных рамок.",
                "Көкжиектерді ашушы: сені жаңашылдық, жарқын әсерлер және әлемге үйреншікті шеңберден тыс қарау мүмкіндігі шабыттандырады.",
                "heart",
                "lavender",
            ),
            (
                "learning_style",
                "Какой стиль обучения тебе подходит?",
                "Саған оқудың қай стилі қолайлы?",
                "Покажет комфортный формат усвоения нового.",
                "Жаңа ақпаратты меңгерудің ыңғайлы форматын көрсетеді.",
                6,
                4,
                "not_started",
                0,
                Jsonb({}),
                "",
                "",
                "cap",
                "teal",
            ),
            (
                "want_to_try",
                "Что ты хочешь попробовать?",
                "Нені байқап көргің келеді?",
                "Соберёт идеи для первых маленьких экспериментов.",
                "Алғашқы шағын тәжірибелерге идеялар жинайды.",
                6,
                4,
                "not_started",
                0,
                Jsonb({}),
                "",
                "",
                "rocket",
                "peach",
            ),
            (
                "what_not_fits",
                "Что тебе не подходит?",
                "Саған не сәйкес келмейді?",
                "Поможет бережно отсечь лишнее давление.",
                "Артық қысымды ұқыпты алып тастауға көмектеседі.",
                6,
                4,
                "not_started",
                0,
                Jsonb({}),
                "",
                "",
                "shield",
                "purple",
            ),
        ]

        for test_item in starter_tests:
            cur.execute(
                """
                INSERT INTO tests (
                    user_id, slug, title_ru, title_kk, desc_ru, desc_kk,
                    questions_count, duration_minutes, status, current_question,
                    answers_json, result_summary_ru, result_summary_kk,
                    icon_key, accent_color
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (user_id, *test_item),
            )

        today = dt.date.today()
        if lang == "kk":
            entries = [
                (
                    today,
                    "Кішкентай әңгіме — үлкен жаңалық",
                    "Бүгін Италиядан келген қызбен сөйлестім. Барлық сөзді білмесем де, маған сондай қызық болды, қателесуден қорықпай кеттім.",
                    "inspiration",
                    "languages",
                    "Языки и общение",
                    "Тілдер және қарым-қатынас",
                ),
                (
                    today - dt.timedelta(days=1),
                    "Әлемді жақынырақ көргім келеді",
                    "Барғым келетін орындардың тізімін жасадым. Мен үшін бастысы көрікті жерлер емес, адамдар мен олардың оқиғалары сияқты.",
                    "anticipation",
                    "travel",
                    "Путешествия",
                    "Саяхат",
                ),
                (
                    today - dt.timedelta(days=2),
                    "Басқаша да үйренуге болады екен",
                    "Ұзын мақаланың орнына қысқа видео көріп, ескертпе жасадым. Осылай есте жақсырақ қалды. Тағы да байқап көргім келеді.",
                    "calm",
                    "learning",
                    "Обучение",
                    "Оқу және даму",
                ),
                (
                    today - dt.timedelta(days=4),
                    "Таңғы серуеннен кейінгі ой",
                    "Жаңа көшелермен асықпай серуендеу ойды жинақтап, шабыт беретінін байқадым.",
                    "curiosity",
                    "travel",
                    "Путешествия",
                    "Саяхат",
                ),
            ]
        else:
            entries = [
                (
                    today,
                    "Маленький разговор — большое открытие",
                    "Сегодня поговорила с девушкой из Италии. Знала не все слова, но мне было так интересно, что я перестала бояться ошибок.",
                    "inspiration",
                    "languages",
                    "Языки и общение",
                    "Тілдер және қарым-қатынас",
                ),
                (
                    today - dt.timedelta(days=1),
                    "Хочется увидеть мир чуть ближе",
                    "Составила список мест, в которые хочу поехать. Кажется, мне важнее не достопримечательности, а люди и их истории.",
                    "anticipation",
                    "travel",
                    "Путешествия",
                    "Саяхат",
                ),
                (
                    today - dt.timedelta(days=2),
                    "Учиться можно по-разному",
                    "Вместо длинной статьи посмотрела короткое видео и сделала заметки. Так запомнилось больше. Хочу попробовать ещё.",
                    "calm",
                    "learning",
                    "Обучение",
                    "Оқу және даму",
                ),
                (
                    today - dt.timedelta(days=4),
                    "Мысли после утренней прогулки",
                    "Заметила, что неспешная прогулка по незнакомым улицам помогает собрать мысли и возвращает ощущение лёгкости.",
                    "curiosity",
                    "travel",
                    "Путешествия",
                    "Саяхат",
                ),
            ]

        for entry_date, title, content, mood, slug, tag_ru, tag_kk in entries:
            cur.execute(
                """
                INSERT INTO diary_entries (
                    user_id, entry_date, title, content, mood_key,
                    interest_slug, interest_tag_ru, interest_tag_kk
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (user_id, entry_date, title, content, mood, slug, tag_ru, tag_kk),
            )

        self._ensure_daily_task(cur, user_id)

    def _fetch_user_context(
        self,
        cur: psycopg.Cursor[dict[str, Any]],
        user_id: int,
    ) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        """Загружает профиль, интересы, тесты и дневник пользователя внутри транзакции."""
        cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user = dict(cur.fetchone() or {})
        cur.execute("SELECT * FROM interests WHERE user_id = %s ORDER BY id ASC", (user_id,))
        interests = [dict(r) for r in cur.fetchall()]
        cur.execute("SELECT * FROM tests WHERE user_id = %s ORDER BY id ASC", (user_id,))
        tests = [dict(r) for r in cur.fetchall()]
        cur.execute(
            """
            SELECT * FROM diary_entries
            WHERE user_id = %s
            ORDER BY entry_date DESC, created_at DESC, id DESC
            """,
            (user_id,),
        )
        diary_entries = [dict(r) for r in cur.fetchall()]
        return user, interests, tests, diary_entries

    def _ensure_daily_task(
        self,
        cur: psycopg.Cursor[dict[str, Any]],
        user_id: int,
    ) -> None:
        """Создаёт персональное задание на сегодняшний день, если его ещё нет."""
        today = dt.date.today()
        cur.execute(
            """
            SELECT id, status, reason_ru FROM daily_tasks
            WHERE user_id = %s AND task_date = %s
            """,
            (user_id, today),
        )
        existing = cur.fetchone()
        if existing is not None and (existing.get("reason_ru") or existing.get("status") != "pending"):
            return

        user, interests, tests, diary_entries = self._fetch_user_context(cur, user_id)
        task = build_personalized_daily_task(user, interests, tests, diary_entries, task_date=today)

        if existing is None:
            cur.execute(
                """
                INSERT INTO daily_tasks (
                    user_id, task_date, interest_slug,
                    title_ru, title_kk, desc_ru, desc_kk,
                    reason_ru, reason_kk, duration_minutes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id, task_date) DO NOTHING
                """,
                (
                    user_id,
                    today,
                    task["interest_slug"],
                    task["title_ru"],
                    task["title_kk"],
                    task["desc_ru"],
                    task["desc_kk"],
                    task["reason_ru"],
                    task["reason_kk"],
                    int(task["duration_minutes"]),
                ),
            )
        elif existing.get("status") == "pending" and not existing.get("reason_ru"):
            cur.execute(
                """
                UPDATE daily_tasks
                SET interest_slug = %s,
                    title_ru = %s,
                    title_kk = %s,
                    desc_ru = %s,
                    desc_kk = %s,
                    reason_ru = %s,
                    reason_kk = %s,
                    duration_minutes = %s
                WHERE id = %s AND user_id = %s AND status = 'pending'
                """,
                (
                    task["interest_slug"],
                    task["title_ru"],
                    task["title_kk"],
                    task["desc_ru"],
                    task["desc_kk"],
                    task["reason_ru"],
                    task["reason_kk"],
                    int(task["duration_minutes"]),
                    int(existing["id"]),
                    user_id,
                ),
            )

    def _ensure_weekly_plan(
        self,
        cur: psycopg.Cursor[dict[str, Any]],
        user_id: int,
    ) -> None:
        """Создаёт персональный недельный план из 3 небольших действий, если на эту неделю его нет."""
        week_start = current_week_start()
        cur.execute(
            """
            SELECT COUNT(*) AS cnt FROM weekly_plan_items
            WHERE user_id = %s AND week_start = %s
            """,
            (user_id, week_start),
        )
        row = cur.fetchone()
        if row and int(row["cnt"]) > 0:
            return

        user, interests, tests, diary_entries = self._fetch_user_context(cur, user_id)
        plan_items = build_weekly_plan(user, interests, tests, diary_entries, limit=3)
        for item in plan_items:
            cur.execute(
                """
                INSERT INTO weekly_plan_items (
                    user_id, week_start, action_key, interest_slug,
                    title_ru, title_kk, desc_ru, desc_kk,
                    reason_ru, reason_kk, duration_minutes, status, position
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending', %s)
                ON CONFLICT (user_id, week_start, action_key) DO NOTHING
                """,
                (
                    user_id,
                    week_start,
                    item["action_key"],
                    item["interest_slug"],
                    item["title_ru"],
                    item["title_kk"],
                    item["desc_ru"],
                    item["desc_kk"],
                    item["reason_ru"],
                    item["reason_kk"],
                    int(item["duration_minutes"]),
                    int(item["position"]),
                ),
            )

    def get_dashboard_data(self, user_id: int) -> dict[str, Any]:
        """Загружает все данные пользователя для главного окна и аналитики."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                self._ensure_daily_task(cur, user_id)
                self._ensure_weekly_plan(cur, user_id)
                conn.commit()

                cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
                user_row = cur.fetchone()
                if user_row is None:
                    raise RuntimeError("User not found")
                user = dict(user_row)
                user.pop("password_hash", None)

                cur.execute(
                    "SELECT * FROM interests WHERE user_id = %s ORDER BY id ASC",
                    (user_id,),
                )
                interests = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    "SELECT * FROM tests WHERE user_id = %s ORDER BY id ASC",
                    (user_id,),
                )
                tests = []
                for r in cur.fetchall():
                    t_row = dict(r)
                    t_row["questions_count"] = len(get_test_questions(str(t_row.get("slug", ""))))
                    tests.append(t_row)

                cur.execute(
                    """
                    SELECT * FROM diary_entries
                    WHERE user_id = %s
                    ORDER BY entry_date DESC, created_at DESC, id DESC
                    """,
                    (user_id,),
                )
                diary_entries = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    """
                    SELECT * FROM daily_tasks
                    WHERE user_id = %s AND task_date = CURRENT_DATE
                    """,
                    (user_id,),
                )
                daily_task = dict(cur.fetchone() or {})

                week_start = current_week_start()
                cur.execute(
                    """
                    SELECT * FROM weekly_plan_items
                    WHERE user_id = %s AND week_start = %s
                    ORDER BY position ASC, id ASC
                    """,
                    (user_id, week_start),
                )
                weekly_plan = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    """
                    SELECT * FROM experiment_notes
                    WHERE user_id = %s
                    ORDER BY created_at DESC
                    LIMIT 10
                    """,
                    (user_id,),
                )
                experiment_notes = [dict(r) for r in cur.fetchall()]

        metrics = self._compute_metrics(user, interests, tests, diary_entries)
        return {
            "user": user,
            "interests": interests,
            "tests": tests,
            "diary_entries": diary_entries,
            "daily_task": daily_task,
            "weekly_plan": weekly_plan,
            "experiment_notes": experiment_notes,
            "metrics": metrics,
        }

    def _compute_metrics(
        self,
        user: dict[str, Any],
        interests: list[dict[str, Any]],
        tests: list[dict[str, Any]],
        diary_entries: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Вычисляет прогресс, раздельную статистику дневника, темы и динамическое AI-наблюдение."""
        total_experiments = sum(int(i.get("experiments_count", 0)) for i in interests)
        interests_count = len(interests)
        tests_completed = sum(1 for t in tests if t.get("status") == "completed")
        tests_started = sum(
            1 for t in tests if t.get("status") in {"in_progress", "completed"}
        )

        diary_stats = compute_diary_stats(diary_entries)
        total_diary_days = diary_stats["total_days"]
        streak = diary_stats["current_streak"]

        # Этап маршрута (1..4)
        route_step = 1
        if interests_count >= 1:
            route_step = 2
        if total_experiments >= 4 or tests_started >= 1:
            route_step = 3
        if tests_completed >= 2 and len(diary_entries) >= 5:
            route_step = 4

        # Заполненность профиля в процентах
        completion = 40
        if user.get("bio"):
            completion += 20
        if user.get("research_goal"):
            completion += 20
        if tests_completed >= 1:
            completion += 20
        completion = min(100, completion)

        # Подсчёт самых частых тем в дневнике
        topic_counts: dict[str, dict[str, Any]] = {}
        for entry in diary_entries:
            slug = entry.get("interest_slug") or "other"
            if slug not in topic_counts:
                topic_counts[slug] = {
                    "slug": slug,
                    "ru": entry.get("interest_tag_ru") or "Развитие",
                    "kk": entry.get("interest_tag_kk") or "Даму",
                    "count": 0,
                }
            topic_counts[slug]["count"] += 1
        top_topics = sorted(
            topic_counts.values(),
            key=lambda x: x["count"],
            reverse=True,
        )[:3]

        # Формирование AI-наблюдения с учётом выбранного стиля ментора
        mentor_style = user.get("mentor_style", "soft")
        active_ints = [i for i in interests if i.get("status") == "in_progress" or i.get("is_saved")] or interests
        top_names_ru = [i["title_ru"] for i in active_ints[:2]] or ["новых тем"]
        top_names_kk = [i["title_kk"] for i in active_ints[:2]] or ["жаңа тақырыптар"]

        if mentor_style == "direct":
            obs_title_ru = f"Твой фокус сейчас: {' и '.join(top_names_ru)}"
            obs_body_ru = (
                "Эти направления дают больше всего отклика. Выдели 5–15 минут на практический шаг сегодня."
            )
            obs_title_kk = f"Қазіргі басты бағытың: {' және '.join(top_names_kk)}"
            obs_body_kk = (
                "Бұл бағыттар ең көп серпін береді. Бүгін тәжірибелік қадамға 5–15 минут бөл."
            )
        elif mentor_style == "flexible":
            obs_title_ru = f"Интересная связь: {' и '.join(top_names_ru)}"
            obs_body_ru = (
                "Можно соединять разные интересы и пробовать короткие форматы под настроение."
            )
            obs_title_kk = f"Қызықты байланыс: {' және '.join(top_names_kk)}"
            obs_body_kk = (
                "Әртүрлі қызығушылықты біріктіріп, көңіл күйіңе қарай қысқа форматтарды байқап көруге болады."
            )
        else:
            obs_title_ru = f"Тебя тянет к темам: {' и '.join(top_names_ru)}"
            obs_body_ru = (
                "Возможно, именно здесь сейчас больше всего живого любопытства и лёгкого отклика."
            )
            obs_title_kk = f"Назарыңды аударған тақырыптар: {' және '.join(top_names_kk)}"
            obs_body_kk = (
                "Дәл осы бағыттарда қазір шынайы қызығушылық пен жеңіл серпін бар сияқты."
            )

        compass = synthesize_inner_compass(tests)

        return {
            "total_experiments": total_experiments,
            "interests_count": interests_count,
            "total_diary_days": total_diary_days,
            "days_with_self": total_diary_days,
            "streak_days": streak,
            "tests_completed": tests_completed,
            "tests_started": tests_started,
            "tests_total": len(tests),
            "route_step": route_step,
            "profile_completion": completion,
            "top_topics": top_topics,
            "obs_title_ru": obs_title_ru,
            "obs_body_ru": obs_body_ru,
            "obs_title_kk": obs_title_kk,
            "obs_body_kk": obs_body_kk,
            "compass": compass,
        }

    def update_daily_task_status(self, user_id: int, status: str) -> dict[str, Any]:
        """Обновляет статус сегодняшнего задания и возвращает его данные."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE daily_tasks
                    SET status = %s
                    WHERE user_id = %s AND task_date = CURRENT_DATE
                    RETURNING id, interest_slug, title_ru, title_kk, status
                    """,
                    (status, user_id),
                )
                row = dict(cur.fetchone() or {})
            conn.commit()
        return row

    def update_weekly_plan_status(
        self,
        user_id: int,
        item_id: int,
        status: str,
    ) -> dict[str, Any]:
        """Обновляет статус элемента недельного плана (completed / skipped_today / pending)."""
        clean_status = status if status in {"pending", "completed", "skipped", "skipped_today"} else "pending"
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE weekly_plan_items
                    SET status = %s,
                        updated_at = NOW()
                    WHERE id = %s AND user_id = %s
                    RETURNING id, interest_slug, title_ru, title_kk, status
                    """,
                    (clean_status, item_id, user_id),
                )
                row = dict(cur.fetchone() or {})
            conn.commit()
        return row

    def replace_weekly_plan_item(self, user_id: int, item_id: int) -> dict[str, Any]:
        """Заменяет действие в недельном плане новым подходящим шагом."""
        week_start = current_week_start()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT action_key FROM weekly_plan_items
                    WHERE user_id = %s AND week_start = %s
                    """,
                    (user_id, week_start),
                )
                existing_keys = {str(r["action_key"]) for r in cur.fetchall()}
                user, interests, tests, diary_entries = self._fetch_user_context(cur, user_id)
                replacement = pick_replacement_weekly_item(
                    user, interests, tests, diary_entries, existing_keys
                )
                cur.execute(
                    """
                    UPDATE weekly_plan_items
                    SET action_key = %s,
                        interest_slug = %s,
                        title_ru = %s,
                        title_kk = %s,
                        desc_ru = %s,
                        desc_kk = %s,
                        reason_ru = %s,
                        reason_kk = %s,
                        duration_minutes = %s,
                        status = 'pending',
                        updated_at = NOW()
                    WHERE id = %s AND user_id = %s
                    RETURNING *
                    """,
                    (
                        replacement["action_key"],
                        replacement["interest_slug"],
                        replacement["title_ru"],
                        replacement["title_kk"],
                        replacement["desc_ru"],
                        replacement["desc_kk"],
                        replacement["reason_ru"],
                        replacement["reason_kk"],
                        int(replacement["duration_minutes"]),
                        item_id,
                        user_id,
                    ),
                )
                row = dict(cur.fetchone() or {})
            conn.commit()
        return row

    def save_experiment_note(
        self,
        user_id: int,
        interest_slug: str,
        liked_text: str,
        want_more: bool | None,
        daily_task_id: int | None = None,
        weekly_item_id: int | None = None,
    ) -> None:
        """Сохраняет короткую заметку после выполненного эксперимента и связывает с интересом и заданием."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO experiment_notes (
                        user_id, daily_task_id, weekly_item_id,
                        interest_slug, liked_text, want_more
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        daily_task_id,
                        weekly_item_id,
                        interest_slug,
                        liked_text.strip(),
                        want_more,
                    ),
                )
            conn.commit()

    def complete_onboarding(
        self,
        user_id: int,
        goal_key: str,
        selected_slugs: list[str],
        skipped: bool = False,
    ) -> None:
        """Сохраняет результат первичного знакомства и подстраивает план под выбранные интересы."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE users
                    SET onboarding_completed = %s,
                        onboarding_skipped = %s,
                        onboarding_goal = %s
                    WHERE id = %s
                    """,
                    (not skipped, skipped, goal_key if not skipped else "", user_id),
                )
                if not skipped and selected_slugs:
                    cur.execute(
                        """
                        UPDATE interests
                        SET is_saved = TRUE,
                            status = 'in_progress'
                        WHERE user_id = %s AND slug = ANY(%s)
                        """,
                        (user_id, selected_slugs),
                    )
                    # Мягко обновляем невыполненное задание дня и план недели под новый выбор
                    cur.execute(
                        """
                        DELETE FROM daily_tasks
                        WHERE user_id = %s AND task_date = CURRENT_DATE AND status = 'pending'
                        """,
                        (user_id,),
                    )
                    cur.execute(
                        """
                        DELETE FROM weekly_plan_items
                        WHERE user_id = %s AND week_start = %s AND status = 'pending'
                        """,
                        (user_id, current_week_start()),
                    )
                    self._ensure_daily_task(cur, user_id)
                    self._ensure_weekly_plan(cur, user_id)
            conn.commit()

    def add_interest(
        self,
        user_id: int,
        title: str,
        desc: str,
        level_key: str,
        accent_color: str,
    ) -> dict[str, Any]:
        """Добавляет новый пользовательский интерес в PostgreSQL."""
        clean_title = title.strip()
        clean_desc = desc.strip() or clean_title
        slug = f"custom_{int(dt.datetime.now().timestamp())}"
        icon_map = {
            "mint": "globe",
            "yellow": "map",
            "teal": "car",
            "lavender": "shirt",
            "indigo": "book",
            "peach": "camera",
        }
        icon_key = icon_map.get(accent_color, "sparkle")
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO interests (
                        user_id, slug, title_ru, title_kk, desc_ru, desc_kk,
                        status, is_saved, level_key, progress_current, progress_total,
                        experiments_count, icon_key, accent_color
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, 'new', FALSE, %s, 1, 5, 1, %s, %s)
                    RETURNING id, slug, title_ru, accent_color
                    """,
                    (
                        user_id,
                        slug,
                        clean_title,
                        clean_title,
                        clean_desc,
                        clean_desc,
                        level_key,
                        icon_key,
                        accent_color,
                    ),
                )
                row = dict(cur.fetchone() or {})
            conn.commit()
        return row

    def toggle_save_interest(self, user_id: int, interest_id: int) -> None:
        """Переключает статус сохранения интереса."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT is_saved, status FROM interests
                    WHERE id = %s AND user_id = %s
                    """,
                    (interest_id, user_id),
                )
                row = cur.fetchone()
                if row is None:
                    return
                new_saved = not bool(row["is_saved"])
                new_status = "saved" if new_saved else "in_progress"
                cur.execute(
                    """
                    UPDATE interests
                    SET is_saved = %s, status = %s
                    WHERE id = %s AND user_id = %s
                    """,
                    (new_saved, new_status, interest_id, user_id),
                )
            conn.commit()

    def advance_interest_step(self, user_id: int, interest_id: int) -> dict[str, Any]:
        """Увеличивает счётчик экспериментов и прогресс выбранного интереса."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE interests
                    SET experiments_count = experiments_count + 1,
                        progress_current = LEAST(progress_total, progress_current + 1),
                        status = CASE WHEN status = 'new' THEN 'in_progress' ELSE status END,
                        level_key = CASE WHEN experiments_count + 1 >= 5 THEN 'high'
                                         WHEN experiments_count + 1 >= 3 THEN 'growing'
                                         ELSE level_key END
                    WHERE id = %s AND user_id = %s
                    RETURNING id, slug, title_ru, title_kk,
                              progress_current, progress_total, status
                    """,
                    (interest_id, user_id),
                )
                row = dict(cur.fetchone() or {})
            conn.commit()
        return row

    def add_experiment_as_interest(self, user_id: int, exp: dict[str, Any]) -> None:
        """Добавляет рекомендованный мини-эксперимент из теста в раздел Исследование."""
        slug = str(exp.get("slug", "custom_exp"))
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM interests WHERE user_id = %s AND slug = %s",
                    (user_id, slug),
                )
                existing = cur.fetchone()
                if existing is not None:
                    cur.execute(
                        """
                        UPDATE interests
                        SET is_saved = TRUE,
                            status = 'in_progress'
                        WHERE id = %s AND user_id = %s
                        """,
                        (int(existing["id"]), user_id),
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO interests (
                            user_id, slug, title_ru, title_kk, desc_ru, desc_kk,
                            status, is_saved, level_key, progress_current, progress_total,
                            experiments_count, icon_key, accent_color
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, 'in_progress', TRUE, 'growing', 1, 4, 1, %s, %s)
                        """,
                        (
                            user_id,
                            slug,
                            str(exp.get("title_ru", "")),
                            str(exp.get("title_kk", "")),
                            str(exp.get("desc_ru", "")),
                            str(exp.get("desc_kk", "")),
                            str(exp.get("icon_key", "sparkle")),
                            str(exp.get("accent_color", "mint")),
                        ),
                    )
            conn.commit()

    def save_test_progress(
        self,
        user_id: int,
        test_id: int,
        current_question: int,
        answers: dict[str, Any] | list[Any],
        completed: bool,
        result_ru: str = "",
        result_kk: str = "",
    ) -> None:
        """Сохраняет промежуточный или итоговый результат прохождения теста."""
        status = "completed" if completed else "in_progress"
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE tests
                    SET status = %s,
                        current_question = %s,
                        answers_json = %s,
                        result_summary_ru = CASE WHEN %s <> '' THEN %s ELSE result_summary_ru END,
                        result_summary_kk = CASE WHEN %s <> '' THEN %s ELSE result_summary_kk END,
                        updated_at = NOW()
                    WHERE id = %s AND user_id = %s
                    """,
                    (
                        status,
                        current_question,
                        Jsonb(answers),
                        result_ru,
                        result_ru,
                        result_kk,
                        result_kk,
                        test_id,
                        user_id,
                    ),
                )
            conn.commit()

    def create_diary_entry(
        self,
        user_id: int,
        entry_date: dt.date,
        title: str,
        content: str,
        mood_key: str,
        interest_slug: str,
        tag_ru: str,
        tag_kk: str,
    ) -> dict[str, Any]:
        """Создаёт новую запись в дневнике."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO diary_entries (
                        user_id, entry_date, title, content, mood_key,
                        interest_slug, interest_tag_ru, interest_tag_kk
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        user_id,
                        entry_date,
                        title.strip(),
                        content.strip(),
                        mood_key,
                        interest_slug,
                        tag_ru,
                        tag_kk,
                    ),
                )
                row = dict(cur.fetchone() or {})
            conn.commit()
        return row

    def update_diary_entry(
        self,
        user_id: int,
        entry_id: int,
        entry_date: dt.date,
        title: str,
        content: str,
        mood_key: str,
        interest_slug: str,
        tag_ru: str,
        tag_kk: str,
    ) -> None:
        """Обновляет существующую запись дневника."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE diary_entries
                    SET entry_date = %s,
                        title = %s,
                        content = %s,
                        mood_key = %s,
                        interest_slug = %s,
                        interest_tag_ru = %s,
                        interest_tag_kk = %s
                    WHERE id = %s AND user_id = %s
                    """,
                    (
                        entry_date,
                        title.strip(),
                        content.strip(),
                        mood_key,
                        interest_slug,
                        tag_ru,
                        tag_kk,
                        entry_id,
                        user_id,
                    ),
                )
            conn.commit()

    def delete_diary_entry(self, user_id: int, entry_id: int) -> None:
        """Удаляет запись дневника."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM diary_entries WHERE id = %s AND user_id = %s",
                    (entry_id, user_id),
                )
            conn.commit()

    def update_profile(
        self,
        user_id: int,
        name: str,
        role_badge: str,
        bio: str,
        research_goal: str,
        daily_pace_minutes: int,
        lang: str,
    ) -> None:
        """Обновляет профиль пользователя."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                if lang == "kk":
                    cur.execute(
                        """
                        UPDATE users
                        SET name = %s, role_badge_kk = %s, bio = %s,
                            research_goal = %s, daily_pace_minutes = %s
                        WHERE id = %s
                        """,
                        (name.strip(), role_badge.strip(), bio.strip(), research_goal.strip(), daily_pace_minutes, user_id),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE users
                        SET name = %s, role_badge_ru = %s, bio = %s,
                            research_goal = %s, daily_pace_minutes = %s
                        WHERE id = %s
                        """,
                        (name.strip(), role_badge.strip(), bio.strip(), research_goal.strip(), daily_pace_minutes, user_id),
                    )
            conn.commit()

    def update_settings(self, user_id: int, settings: dict[str, Any]) -> None:
        """Сохраняет пользовательские настройки (язык, тема, напоминания, анимации, AI-ментор)."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE users
                    SET language = %s,
                        timezone = %s,
                        theme_mode = %s,
                        mentor_style = %s,
                        personal_insights = %s,
                        reminders_enabled = %s,
                        notify_time = %s,
                        notify_daily_task = %s,
                        notify_diary_time = %s,
                        notify_news = %s,
                        reduce_animations = %s,
                        remember_session = %s
                    WHERE id = %s
                    """,
                    (
                        settings["language"],
                        settings["timezone"],
                        settings["theme_mode"],
                        settings["mentor_style"],
                        bool(settings["personal_insights"]),
                        bool(settings.get("reminders_enabled", False)),
                        str(settings.get("notify_time", "20:00"))[:8],
                        bool(settings["notify_daily_task"]),
                        bool(settings["notify_diary_time"]),
                        bool(settings["notify_news"]),
                        bool(settings.get("reduce_animations", False)),
                        bool(settings.get("remember_session", True)),
                        user_id,
                    ),
                )
            conn.commit()

    def change_password(
        self,
        user_id: int,
        old_password: str,
        new_password: str,
    ) -> bool:
        """Меняет пароль пользователя после проверки текущего пароля."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,))
                row = cur.fetchone()
                if row is None or not verify_password(old_password, row["password_hash"]):
                    return False
                new_hash = hash_password(new_password)
                cur.execute(
                    "UPDATE users SET password_hash = %s WHERE id = %s",
                    (new_hash, user_id),
                )
            conn.commit()
        return True

    def export_user_data(self, user_id: int) -> str:
        """Формирует JSON-дамп всех данных пользователя для экспорта."""
        data = self.get_dashboard_data(user_id)
        return json.dumps(data, ensure_ascii=False, indent=2, default=str)

    def clear_diary_and_progress(self, user_id: int) -> None:
        """Очищает записи дневника и сбрасывает прогресс тестов пользователя."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM diary_entries WHERE user_id = %s", (user_id,))
                cur.execute(
                    """
                    UPDATE tests
                    SET status = 'not_started',
                        current_question = 0,
                        answers_json = '[]'::jsonb,
                        result_summary_ru = '',
                        result_summary_kk = '',
                        updated_at = NOW()
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
            conn.commit()

    def create_support_request(
        self,
        user_id: int,
        subject: str,
        message: str,
    ) -> None:
        """Сохраняет обращение пользователя в службу поддержки."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO support_requests (user_id, subject, message)
                    VALUES (%s, %s, %s)
                    """,
                    (user_id, subject.strip(), message.strip()),
                )
            conn.commit()

    # --- Журнал активности (activity_service.py) ---------------------------

    @staticmethod
    def _activity_row_to_event(row: dict[str, Any]) -> dict[str, Any]:
        """Преобразует строку activity_events в формат события журнала."""
        stamp = row["timestamp"]
        if isinstance(stamp, dt.datetime):
            stamp_text = stamp.astimezone().isoformat(timespec="seconds")
        else:
            stamp_text = str(stamp)
        return {
            "id": str(row["id"]),
            "type": str(row["type"]),
            "timestamp": stamp_text,
            "localDate": row["local_date"].isoformat(),
            "refId": row["ref_id"],
            "title": row["title"],
            "meta": dict(row["meta"] or {}),
            "deleted": bool(row["deleted"]),
            "version": int(row.get("schema_version") or ACTIVITY_SCHEMA_VERSION),
        }

    def activity_append(self, user_id: int, event: dict[str, Any]) -> None:
        """Добавляет одно событие в журнал активности."""
        moment = dt.datetime.fromisoformat(str(event["timestamp"]))
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO activity_events (
                        id, user_id, type, timestamp, local_date,
                        ref_id, title, meta, deleted, schema_version
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        str(event["id"]),
                        user_id,
                        str(event["type"]),
                        moment,
                        dt.date.fromisoformat(str(event["localDate"])),
                        event.get("refId"),
                        event.get("title"),
                        Jsonb(dict(event.get("meta") or {})),
                        bool(event.get("deleted", False)),
                        int(event.get("version", ACTIVITY_SCHEMA_VERSION)),
                    ),
                )
            conn.commit()

    def activity_find_duplicate(
        self,
        user_id: int,
        type_: str,
        ref_id: str | None,
        local_date: str,
    ) -> dict[str, Any] | None:
        """Ищет уже записанное событие того же типа/объекта за локальный день."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM activity_events
                    WHERE user_id = %s AND type = %s AND local_date = %s
                      AND ref_id IS NOT DISTINCT FROM %s
                      AND deleted = FALSE
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    (user_id, type_, dt.date.fromisoformat(local_date), ref_id),
                )
                row = cur.fetchone()
        return self._activity_row_to_event(dict(row)) if row is not None else None

    def activity_update(
        self,
        user_id: int,
        event_id: str,
        timestamp: str,
        title: str | None,
        meta: dict[str, Any],
    ) -> None:
        """Обновляет время/заголовок/meta существующего события (дедупликация)."""
        moment = dt.datetime.fromisoformat(str(timestamp))
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE activity_events
                    SET timestamp = %s,
                        title = COALESCE(%s, title),
                        meta = %s
                    WHERE id = %s AND user_id = %s
                    """,
                    (moment, title, Jsonb(dict(meta)), str(event_id), user_id),
                )
            conn.commit()

    def activity_list(
        self,
        user_id: int,
        from_date: dt.date | None = None,
        to_date: dt.date | None = None,
        type_: str | None = None,
    ) -> list[dict[str, Any]]:
        """Возвращает события пользователя за диапазон дат (включительно)."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM activity_events
                    WHERE user_id = %s
                      AND (%s::date IS NULL OR local_date >= %s::date)
                      AND (%s::date IS NULL OR local_date <= %s::date)
                      AND (%s::text IS NULL OR type = %s::text)
                    ORDER BY timestamp ASC, created_at ASC
                    """,
                    (user_id, from_date, from_date, to_date, to_date, type_, type_),
                )
                rows = cur.fetchall()
        return [self._activity_row_to_event(dict(r)) for r in rows]

    def activity_delete_seeded(self, user_id: int) -> int:
        """Удаляет только демо-события (meta.seed = true), не трогая реальные."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM activity_events
                    WHERE user_id = %s AND (meta ->> 'seed') = 'true'
                    """,
                    (user_id,),
                )
                removed = cur.rowcount
            conn.commit()
        return int(removed)

    def activity_mark_ref_deleted(self, user_id: int, type_: str, ref_id: str) -> int:
        """Помечает события удалённого объекта (deleted: true), не удаляя их."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE activity_events
                    SET deleted = TRUE
                    WHERE user_id = %s AND type = %s AND ref_id = %s
                    """,
                    (user_id, type_, str(ref_id)),
                )
                touched = cur.rowcount
            conn.commit()
        return int(touched)

    def find_user_id_by_email(self, email: str) -> int | None:
        """Находит id пользователя по почте (для dev-CLI журнала активности)."""
        clean = email.strip().lower()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE LOWER(email) = %s", (clean,))
                row = cur.fetchone()
        return int(row["id"]) if row is not None else None
