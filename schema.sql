-- Схема базы данных PostgreSQL для приложения AI Compass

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

-- Одноразовые коды подтверждения почты (хранится только HMAC-хеш)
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

-- Безопасные миграции для совместимости с существующей базой данных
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
