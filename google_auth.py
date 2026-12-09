"""Вход через Google для десктопного приложения.

Используется OAuth 2.0 Authorization Code + PKCE с локальным редиректом
на http://127.0.0.1:<порт>/oauth2callback — это стандартная схема для
нативных приложений: браузер открывается системный, токен приходит
на локальный сокет и никуда не сохраняется.

Нужны переменные окружения (или .env):
    GOOGLE_CLIENT_ID
    GOOGLE_CLIENT_SECRET
Тип клиента в Google Cloud Console — "Desktop app".
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Callable

from config import env

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"
SCOPES = "openid email profile"
CALLBACK_PATH = "/oauth2callback"
DEFAULT_TIMEOUT_SECONDS = 240

_SUCCESS_PAGE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><title>AI Compass</title></head>
<body style="font-family:-apple-system,Segoe UI,sans-serif;background:#f8f6ef;color:#1e2822;
display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
<div style="text-align:center;max-width:420px;padding:32px;background:#fff;border-radius:20px">
<div style="font-size:34px">✦</div>
<h2 style="margin:12px 0 8px">Готово</h2>
<p style="color:#5b665f">Можно закрыть эту вкладку и вернуться в AI Compass.</p>
</div></body></html>"""


class GoogleAuthError(RuntimeError):
    """Общая ошибка входа через Google."""


class GoogleAuthNotConfigured(GoogleAuthError):
    """Не заданы GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET."""


class GoogleAuthCancelled(GoogleAuthError):
    """Пользователь закрыл окно или отклонил доступ."""


@dataclass(frozen=True)
class GoogleProfile:
    """Данные подтверждённого аккаунта Google."""

    email: str
    name: str
    sub: str
    picture: str = ""


def client_config() -> tuple[str, str]:
    """Возвращает client_id и client_secret или бросает GoogleAuthNotConfigured."""
    client_id = env("GOOGLE_CLIENT_ID")
    client_secret = env("GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise GoogleAuthNotConfigured("google_not_configured")
    return client_id, client_secret


def is_configured() -> bool:
    """True, если Google OAuth настроен."""
    return bool(env("GOOGLE_CLIENT_ID") and env("GOOGLE_CLIENT_SECRET"))


def _pkce_pair() -> tuple[str, str]:
    """Генерирует code_verifier и S256 code_challenge."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii").rstrip("=")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def build_auth_url(client_id: str, redirect_uri: str, code_challenge: str, state: str) -> str:
    """Собирает URL страницы согласия Google."""
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPES,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "state": state,
        "prompt": "select_account",
    }
    return f"{AUTH_ENDPOINT}?{urllib.parse.urlencode(params)}"


def _post_form(url: str, data: dict[str, str], timeout: float = 20.0) -> dict[str, object]:
    """POST application/x-www-form-urlencoded с JSON-ответом."""
    body = urllib.parse.urlencode(data).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise GoogleAuthError(f"token_request_failed:{exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise GoogleAuthError("network_error") from exc


def exchange_code(
    client_id: str,
    client_secret: str,
    code: str,
    redirect_uri: str,
    code_verifier: str,
) -> dict[str, object]:
    """Меняет authorization code на access token."""
    return _post_form(
        TOKEN_ENDPOINT,
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "code_verifier": code_verifier,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        },
    )


def fetch_profile(access_token: str, timeout: float = 20.0) -> GoogleProfile:
    """Запрашивает профиль пользователя по access token."""
    request = urllib.request.Request(
        USERINFO_ENDPOINT,
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise GoogleAuthError(f"userinfo_failed:{exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise GoogleAuthError("network_error") from exc

    if not isinstance(data, dict):
        raise GoogleAuthError("userinfo_invalid")

    email = str(data.get("email") or "").strip().lower()
    if not email:
        raise GoogleAuthError("email_missing")
    if data.get("email_verified") is False:
        raise GoogleAuthError("email_not_verified")

    return GoogleProfile(
        email=email,
        name=str(data.get("name") or "").strip(),
        sub=str(data.get("sub") or "").strip(),
        picture=str(data.get("picture") or "").strip(),
    )


def sign_in(
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    browser_opener: Callable[[str], bool] | None = None,
    cancel_event: threading.Event | None = None,
) -> GoogleProfile:
    """Полный вход через Google: браузер → локальный callback → профиль.

    Блокирующий вызов: запускайте его в фоновом потоке, не в UI.
    Установка cancel_event закрывает локальный сервер и прерывает ожидание.
    """
    client_id, client_secret = client_config()
    verifier, challenge = _pkce_pair()
    state = secrets.token_urlsafe(24)
    result: dict[str, str] = {}
    done = threading.Event()

    class _CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (имя задаёт http.server)
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != CALLBACK_PATH:
                self.send_response(404)
                self.end_headers()
                return

            query = urllib.parse.parse_qs(parsed.query)
            if query.get("state", [""])[0] != state:
                result["error"] = "state_mismatch"
            elif "error" in query:
                result["error"] = str(query["error"][0])
            else:
                result["code"] = str(query.get("code", [""])[0])

            body = _SUCCESS_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            done.set()

        def log_message(self, *_args: object) -> None:
            """Не засоряем stdout приложением HTTP-лога."""

    server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    port = int(server.server_port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        redirect_uri = f"http://127.0.0.1:{port}{CALLBACK_PATH}"
        url = build_auth_url(client_id, redirect_uri, challenge, state)
        opener = browser_opener or webbrowser.open
        try:
            opener(url)
        except Exception as exc:  # noqa: BLE001 — браузер может быть любым
            raise GoogleAuthError("browser_failed") from exc

        deadline = time.monotonic() + timeout_seconds
        while not done.wait(0.2):
            if cancel_event is not None and cancel_event.is_set():
                raise GoogleAuthCancelled("cancelled_by_user")
            if time.monotonic() > deadline:
                raise GoogleAuthCancelled("timeout")
        if result.get("error"):
            raise GoogleAuthCancelled(result["error"])
        code = result.get("code", "")
        if not code:
            raise GoogleAuthError("code_missing")
    finally:
        server.shutdown()
        server.server_close()

    tokens = exchange_code(client_id, client_secret, code, redirect_uri, verifier)
    access_token = str(tokens.get("access_token") or "")
    if not access_token:
        raise GoogleAuthError("access_token_missing")
    return fetch_profile(access_token)
