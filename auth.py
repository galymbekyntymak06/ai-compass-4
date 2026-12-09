"""Модуль аутентификации, хеширования паролей и валидации форм."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
from pathlib import Path

PBKDF2_ITERATIONS = 260_000
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
SESSION_FILE = Path.home() / ".ai_compass_session.json"


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Хеширует пароль алгоритмом PBKDF2-HMAC-SHA256 с криптографической солью."""
    if salt is None:
        salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Проверяет соответствие пароля сохранённому хешу."""
    try:
        algorithm, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate, expected)


def is_valid_email(email: str) -> bool:
    """Проверяет формат электронной почты."""
    cleaned = email.strip()
    return 5 <= len(cleaned) <= 254 and bool(EMAIL_PATTERN.match(cleaned))


def validate_password_strength(password: str) -> str | None:
    """Возвращает ключ ошибки валидации пароля или None, если пароль надёжен."""
    if len(password) < 8:
        return "err_password_short"
    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        return "err_password_weak"
    return None


def validate_registration_fields(
    name: str,
    email: str,
    password: str,
    terms_accepted: bool,
) -> dict[str, str]:
    """Валидирует поля формы регистрации и возвращает словарь {поле: ключ_ошибки}."""
    errors: dict[str, str] = {}
    if not name.strip():
        errors["name"] = "err_name_required"
    if not is_valid_email(email):
        errors["email"] = "err_email_invalid"
    pw_err = validate_password_strength(password)
    if pw_err is not None:
        errors["password"] = pw_err
    if not terms_accepted:
        errors["terms"] = "err_terms_required"
    return errors


def validate_login_fields(email: str, password: str) -> dict[str, str]:
    """Валидирует поля формы входа и возвращает словарь {поле: ключ_ошибки}."""
    errors: dict[str, str] = {}
    if not is_valid_email(email):
        errors["email"] = "err_email_invalid"
    if not password:
        errors["password"] = "err_password_required"
    return errors


def generate_session_token() -> str:
    """Генерирует криптостойкий токен сессии."""
    return secrets.token_urlsafe(32)


def save_local_session_token(token: str) -> None:
    """Сохраняет токен активной сессии локально для авто-входа."""
    try:
        SESSION_FILE.write_text(
            json.dumps({"token": token}, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        pass


def load_local_session_token() -> str | None:
    """Загружает токен сохранённой сессии, если он существует."""
    try:
        if not SESSION_FILE.exists():
            return None
        data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        token = data.get("token")
        return str(token) if token else None
    except (OSError, ValueError, TypeError):
        return None


def clear_local_session_token() -> None:
    """Удаляет локально сохранённый токен сессии при выходе."""
    try:
        if SESSION_FILE.exists():
            SESSION_FILE.unlink()
    except OSError:
        pass
