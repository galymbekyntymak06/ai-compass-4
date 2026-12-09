"""Отправка письма с кодом подтверждения через SMTP.

Настройки берутся из переменных окружения (или .env):
    SMTP_HOST       — например smtp.gmail.com
    SMTP_PORT       — 587 (STARTTLS) или 465 (SSL)
    SMTP_SECURITY   — starttls | ssl | none (по умолчанию starttls)
    SMTP_USER       — логин, обычно адрес почты
    SMTP_PASSWORD   — пароль приложения (для Gmail — App Password)
    SMTP_FROM       — адрес отправителя (по умолчанию SMTP_USER)
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from config import env

DEFAULT_TIMEOUT_SECONDS = 20
SUBJECTS = {
    "ru": "Код подтверждения AI Compass",
    "kk": "AI Compass растау коды",
}


class MailNotConfigured(RuntimeError):
    """SMTP не настроен — отправка невозможна."""


class MailDeliveryError(RuntimeError):
    """SMTP настроен, но отправить письмо не удалось."""


def smtp_config() -> dict[str, object]:
    """Собирает настройки SMTP и проверяет, что заполнено минимально нужное."""
    host = env("SMTP_HOST")
    sender = env("SMTP_FROM") or env("SMTP_USER")
    if not host or not sender:
        raise MailNotConfigured("mail_not_configured")

    try:
        port = int(env("SMTP_PORT", "587"))
    except ValueError:
        port = 587

    security = env("SMTP_SECURITY", "starttls").lower()
    if security not in {"starttls", "ssl", "none"}:
        security = "starttls"

    return {
        "host": host,
        "port": port,
        "security": security,
        "user": env("SMTP_USER"),
        "password": env("SMTP_PASSWORD"),
        "sender": sender,
        "sender_name": env("SMTP_FROM_NAME", "AI Compass"),
    }


def is_configured() -> bool:
    """True, если SMTP настроен достаточно для отправки письма."""
    try:
        smtp_config()
    except MailNotConfigured:
        return False
    return True


def _format_sender(sender: str, display_name: str) -> str:
    """Собирает корректный заголовок From, не дублируя имя отправителя."""
    sender = (sender or "").strip()
    if "<" in sender and ">" in sender:
        return sender
    return formataddr((display_name, sender))


def build_message(to_email: str, code: str, ttl_minutes: int, lang: str) -> EmailMessage:
    """Формирует письмо с кодом подтверждения."""
    language = lang if lang in {"ru", "kk"} else "ru"
    if language == "kk":
        body_text = (
            f"Сәлеметсіз бе!\n\n"
            f"AI Compass-қа тіркелуді растау үшін код:\n\n    {code}\n\n"
            f"Код {ttl_minutes} минут ішінде жарамды. Егер тіркелмесеңіз, бұл хатты елемеңіз.\n\n"
            f"— AI Compass"
        )
        body_html = (
            f"<p>Сәлеметсіз бе!</p><p>AI Compass-қа тіркелуді растау үшін код:</p>"
            f"<p style=\"font-size:30px;font-weight:700;letter-spacing:6px\">{code}</p>"
            f"<p>Код {ttl_minutes} минут ішінде жарамды. Егер тіркелмесеңіз, бұл хатты елемеңіз.</p>"
        )
    else:
        body_text = (
            f"Здравствуйте!\n\n"
            f"Код для подтверждения регистрации в AI Compass:\n\n    {code}\n\n"
            f"Код действует {ttl_minutes} минут. Если вы не регистрировались, просто проигнорируйте письмо.\n\n"
            f"— AI Compass"
        )
        body_html = (
            f"<p>Здравствуйте!</p><p>Код для подтверждения регистрации в AI Compass:</p>"
            f"<p style=\"font-size:30px;font-weight:700;letter-spacing:6px\">{code}</p>"
            f"<p>Код действует {ttl_minutes} минут. Если вы не регистрировались, просто проигнорируйте письмо.</p>"
        )

    cfg = smtp_config()
    message = EmailMessage()
    message["Subject"] = SUBJECTS[language]
    message["From"] = _format_sender(str(cfg["sender"]), str(cfg["sender_name"]))
    message["To"] = to_email
    message.set_content(body_text)
    message.add_alternative(body_html, subtype="html")
    return message


def send_verification_code(
    to_email: str,
    code: str,
    ttl_minutes: int = 10,
    lang: str = "ru",
) -> None:
    """Отправляет письмо с кодом. Бросает MailNotConfigured / MailDeliveryError."""
    cfg = smtp_config()
    message = build_message(to_email, code, ttl_minutes, lang)

    host = str(cfg["host"])
    port = int(cfg["port"])  # type: ignore[arg-type]
    security = str(cfg["security"])
    user = str(cfg["user"])
    password = str(cfg["password"])

    try:
        if security == "ssl":
            client: smtplib.SMTP = smtplib.SMTP_SSL(
                host, port, timeout=DEFAULT_TIMEOUT_SECONDS, context=ssl.create_default_context()
            )
        else:
            client = smtplib.SMTP(host, port, timeout=DEFAULT_TIMEOUT_SECONDS)
        with client:
            client.ehlo()
            if security == "starttls":
                client.starttls(context=ssl.create_default_context())
                client.ehlo()
            if user:
                client.login(user, password)
            client.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        raise MailDeliveryError(str(exc) or "smtp_error") from exc
