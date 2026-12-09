"""Загрузка переменных окружения из .env рядом с проектом.

Приложению нужны секреты (Google OAuth, SMTP). Чтобы не прописывать их
вручную в терминале и не хранить в коде, значения читаются из файла .env,
который лежит в корне проекта и не попадает в git.
"""

from __future__ import annotations

import os
import ssl
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
ENV_FILE = PROJECT_ROOT / ".env"

# Готовые бандлы корневых сертификатов, которые есть в macOS и Homebrew
CERT_BUNDLE_CANDIDATES = (
    Path("/etc/ssl/cert.pem"),
    Path("/usr/local/etc/openssl/cert.pem"),
    Path("/opt/homebrew/etc/openssl@3/cert.pem"),
)

_loaded = False


def ensure_ca_bundle() -> str:
    """Подключает системный бандл CA, если Python его не видит.

    Сборка Python без «Install Certificates.command» создаёт TLS-контекст без
    корневых сертификатов, и тогда падают и SMTP, и HTTPS-запросы (вход через
    Google). Путь из SSL_CERT_FILE подхватывают и ssl, и urllib.
    """
    current = os.environ.get("SSL_CERT_FILE", "")
    if current and Path(current).is_file():
        return current
    if ssl.create_default_context().get_ca_certs():
        return ""

    for candidate in CERT_BUNDLE_CANDIDATES:
        if candidate.is_file():
            os.environ["SSL_CERT_FILE"] = str(candidate)
            return str(candidate)
    return ""


CA_BUNDLE = ensure_ca_bundle()


def _parse_env(raw: str) -> dict[str, str]:
    """Разбирает простое содержимое .env (KEY=VALUE, # — комментарий)."""
    values: dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value
    return values


def load_dotenv(path: Path | None = None) -> None:
    """Загружает .env, не перезаписывая уже заданные переменные окружения."""
    global _loaded
    if _loaded:
        return
    _loaded = True

    env_path = path or ENV_FILE
    try:
        raw = env_path.read_text(encoding="utf-8")
    except OSError:
        return

    for key, value in _parse_env(raw).items():
        if key not in os.environ:
            os.environ[key] = value


def env(name: str, default: str = "") -> str:
    """Возвращает значение переменной окружения без пробелов по краям."""
    return (os.environ.get(name) or default).strip()


def is_dev_mode() -> bool:
    """True только для запуска из исходников (dev), False для production-сборки.

    Демо-инструменты (кнопки заполнения журнала активности) показываются лишь
    в dev. Собрать «production»: `AI_COMPASS_ENV=production` или упакованное
    приложение (PyInstaller выставляет sys.frozen).
    """
    if getattr(sys, "frozen", False):
        return False
    return env("AI_COMPASS_ENV").lower() not in {"production", "prod"}
