"""Экран регистрации и входа (Создать аккаунт / Тіркелу и Войти / Кіру)."""

from __future__ import annotations

import threading
from typing import Any

import google_auth
import mailer
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from auth import (
    save_local_session_token,
    validate_login_fields,
    validate_registration_fields,
)
from db import (
    EMAIL_CODE_COOLDOWN_SECONDS,
    DatabaseService,
    DbTaskRunner,
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    InvalidVerificationCodeError,
)
from i18n import I18nManager
from theme import ThemePalette
from widgets.dialogs import InfoDialog
from widgets.glass_card import GlassCard, PillBadge
from widgets.illustrations import BrandLogoWidget, CompassIllustration
from widgets.toggle import SegmentedControl


def _cooldown_from_error(err_msg: str) -> int:
    """Достаёт из текста серверной ошибки «подожди N секунд»."""
    marker = "code_cooldown:"
    if marker not in err_msg:
        return 0
    tail = err_msg.split(marker, 1)[1].strip()
    digits = "".join(ch for ch in tail if ch.isdigit())[:4]
    return int(digits) if digits else EMAIL_CODE_COOLDOWN_SECONDS


class AuthScreen(QWidget):
    """Окно регистрации и входа в стиле Liquid Glass."""

    authenticated = Signal(dict)

    def __init__(
        self,
        db: DatabaseService,
        runner: DbTaskRunner,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._db = db
        self._runner = runner
        self._i18n = i18n
        self._palette = palette
        self._mode = "register"  # "register" или "login"
        self._busy = False
        self._show_pw = False
        self._code_step = False
        self._pending_signup: dict[str, str] | None = None
        self._code_cooldown = 0
        self._google_cancel: threading.Event | None = None

        self._cooldown_timer = QTimer(self)
        self._cooldown_timer.setInterval(1000)
        self._cooldown_timer.timeout.connect(self._tick_cooldown)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        root.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)

        page = QVBoxLayout(container)
        page.setContentsMargins(36, 22, 36, 22)
        page.setSpacing(18)

        # Верхняя шапка авторизации
        header = QHBoxLayout()
        header.setSpacing(10)
        self._logo = BrandLogoWidget(34, container)
        self._brand_lbl = QLabel("AI Compass", container)
        self._brand_lbl.setStyleSheet("font-size: 16px; font-weight: 700;")
        header.addWidget(self._logo)
        header.addWidget(self._brand_lbl)
        header.addStretch(1)

        # Переключатель языка (Русский / Қазақша)
        self._lang_switch = SegmentedControl(
            palette,
            [("ru", "Русский"), ("kk", "Қазақша")],
            selected_key=i18n.lang,
            parent=container,
        )
        self._lang_switch.setFixedWidth(186)
        self._lang_switch.selectionChanged.connect(self._on_lang_changed)
        header.addWidget(self._lang_switch)

        header.addSpacing(14)
        self._switch_prompt = QLabel(container)
        self._switch_btn = QPushButton(container)
        self._switch_btn.setObjectName("LinkButton")
        self._switch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._switch_btn.clicked.connect(self._toggle_mode)
        header.addWidget(self._switch_prompt)
        header.addWidget(self._switch_btn)
        page.addLayout(header)

        page.addStretch(1)

        # Центральная 2-колоночная композиция
        center_wrap = QHBoxLayout()
        center_wrap.setSpacing(28)
        center_wrap.addStretch(1)

        # Левая мятная стеклянная панель приветствия
        self._hero_card = GlassCard(palette, variant="mint", radius=26, hoverable=False, parent=container)
        self._hero_card.setFixedWidth(440)
        hero_l = QVBoxLayout(self._hero_card)
        hero_l.setContentsMargins(30, 28, 30, 26)
        hero_l.setSpacing(16)

        self._hero_pill = PillBadge("", palette, tone="neutral", parent=self._hero_card)
        hero_l.addWidget(self._hero_pill, alignment=Qt.AlignmentFlag.AlignLeft)

        self._hero_title = QLabel(self._hero_card)
        self._hero_title.setWordWrap(True)
        hero_l.addWidget(self._hero_title)

        self._hero_sub = QLabel(self._hero_card)
        self._hero_sub.setWordWrap(True)
        hero_l.addWidget(self._hero_sub)

        hero_mid = QHBoxLayout()
        hero_mid.setSpacing(12)
        steps_col = QVBoxLayout()
        steps_col.setSpacing(14)

        self._step_widgets: list[tuple[QLabel, QLabel, QLabel]] = []
        for num in ("01", "02", "03"):
            row = QHBoxLayout()
            row.setSpacing(10)
            num_lbl = QLabel(num, self._hero_card)
            num_lbl.setFixedSize(26, 26)
            num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            txt_col = QVBoxLayout()
            txt_col.setSpacing(2)
            st_title = QLabel(self._hero_card)
            st_desc = QLabel(self._hero_card)
            st_desc.setWordWrap(True)
            txt_col.addWidget(st_title)
            txt_col.addWidget(st_desc)
            row.addWidget(num_lbl, alignment=Qt.AlignmentFlag.AlignTop)
            row.addLayout(txt_col, 1)
            steps_col.addLayout(row)
            self._step_widgets.append((num_lbl, st_title, st_desc))

        hero_mid.addLayout(steps_col, 1)
        self._compass = CompassIllustration(palette, size=134, parent=self._hero_card)
        hero_mid.addWidget(self._compass, alignment=Qt.AlignmentFlag.AlignVCenter)
        hero_l.addLayout(hero_mid)

        hero_l.addStretch(1)
        self._hero_footer = QLabel(self._hero_card)
        self._hero_footer.setWordWrap(True)
        hero_l.addWidget(self._hero_footer)

        # Правая карточка формы регистрации/входа
        self._form_card = GlassCard(palette, variant="default", radius=26, hoverable=False, parent=container)
        self._form_card.setFixedWidth(430)
        form_l = QVBoxLayout(self._form_card)
        form_l.setContentsMargins(30, 28, 30, 26)
        form_l.setSpacing(10)

        self._form_title = QLabel(self._form_card)
        self._form_sub = QLabel(self._form_card)
        self._form_sub.setWordWrap(True)
        form_l.addWidget(self._form_title)
        form_l.addWidget(self._form_sub)
        form_l.addSpacing(4)

        google_row = QHBoxLayout()
        google_row.setSpacing(8)
        self._google_btn = QPushButton(self._form_card)
        self._google_btn.setObjectName("GlassButton")
        self._google_btn.setFixedHeight(42)
        self._google_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._google_btn.clicked.connect(self._on_google_clicked)
        # Появляется только пока ждём возврата из браузера
        self._google_cancel_btn = QPushButton(self._form_card)
        self._google_cancel_btn.setObjectName("LinkButton")
        self._google_cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._google_cancel_btn.setFixedHeight(42)
        self._google_cancel_btn.clicked.connect(self._on_google_cancel)
        self._google_cancel_btn.hide()
        google_row.addWidget(self._google_btn, 1)
        google_row.addWidget(self._google_cancel_btn)
        form_l.addLayout(google_row)

        # Разделитель "или"
        div_row = QHBoxLayout()
        div_row.setSpacing(10)
        self._div_left = QFrame(self._form_card)
        self._div_left.setFrameShape(QFrame.Shape.HLine)
        self._div_lbl = QLabel(self._form_card)
        self._div_right = QFrame(self._form_card)
        self._div_right.setFrameShape(QFrame.Shape.HLine)
        div_row.addWidget(self._div_left, 1)
        div_row.addWidget(self._div_lbl)
        div_row.addWidget(self._div_right, 1)
        form_l.addLayout(div_row)

        # Поле: Имя (только при регистрации)
        self._name_wrap = QWidget(self._form_card)
        nw_l = QVBoxLayout(self._name_wrap)
        nw_l.setContentsMargins(0, 0, 0, 0)
        nw_l.setSpacing(4)
        self._name_lbl = QLabel(self._name_wrap)
        self._name_input = QLineEdit(self._name_wrap)
        self._name_err = QLabel(self._name_wrap)
        self._name_err.hide()
        nw_l.addWidget(self._name_lbl)
        nw_l.addWidget(self._name_input)
        nw_l.addWidget(self._name_err)
        form_l.addWidget(self._name_wrap)

        # Поле: Email
        self._email_lbl = QLabel(self._form_card)
        self._email_input = QLineEdit(self._form_card)
        self._email_err = QLabel(self._form_card)
        self._email_err.hide()
        form_l.addWidget(self._email_lbl)
        form_l.addWidget(self._email_input)
        form_l.addWidget(self._email_err)

        # Поле: Пароль + кнопка показать/скрыть
        self._pw_lbl = QLabel(self._form_card)
        pw_row = QHBoxLayout()
        pw_row.setSpacing(6)
        self._pw_input = QLineEdit(self._form_card)
        self._pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw_eye_btn = QPushButton("👁", self._form_card)
        self._pw_eye_btn.setObjectName("GlassButton")
        self._pw_eye_btn.setFixedSize(40, 38)
        self._pw_eye_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pw_eye_btn.clicked.connect(self._toggle_pw_visibility)
        pw_row.addWidget(self._pw_input, 1)
        pw_row.addWidget(self._pw_eye_btn)

        self._pw_hint = QLabel(self._form_card)
        self._pw_hint.setWordWrap(True)
        self._pw_err = QLabel(self._form_card)
        self._pw_err.setWordWrap(True)
        self._pw_err.hide()

        form_l.addWidget(self._pw_lbl)
        form_l.addLayout(pw_row)
        form_l.addWidget(self._pw_hint)
        form_l.addWidget(self._pw_err)

        # Чекбокс согласия или запоминания сессии
        self._terms_cb = QCheckBox(self._form_card)
        self._terms_err = QLabel(self._form_card)
        self._terms_err.hide()
        self._remember_cb = QCheckBox(self._form_card)
        self._remember_cb.setChecked(True)
        self._remember_cb.hide()
        form_l.addWidget(self._terms_cb)
        form_l.addWidget(self._terms_err)
        form_l.addWidget(self._remember_cb)

        self._form_err = QLabel(self._form_card)
        self._form_err.setWordWrap(True)
        self._form_err.hide()
        form_l.addWidget(self._form_err)

        form_l.addSpacing(4)
        self._submit_btn = QPushButton(self._form_card)
        self._submit_btn.setObjectName("PrimaryButton")
        self._submit_btn.setFixedHeight(44)
        self._submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._submit_btn.clicked.connect(self._on_submit)
        form_l.addWidget(self._submit_btn)

        # Шаг подтверждения почты: код из письма
        self._code_wrap = QWidget(self._form_card)
        cw_l = QVBoxLayout(self._code_wrap)
        cw_l.setContentsMargins(0, 0, 0, 0)
        cw_l.setSpacing(8)

        self._code_title = QLabel(self._code_wrap)
        self._code_title.setWordWrap(True)
        self._code_sub = QLabel(self._code_wrap)
        self._code_sub.setWordWrap(True)
        self._code_lbl = QLabel(self._code_wrap)
        self._code_input = QLineEdit(self._code_wrap)
        self._code_input.setMaxLength(6)
        self._code_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._code_input.returnPressed.connect(self._on_verify_code)
        self._code_err = QLabel(self._code_wrap)
        self._code_err.setWordWrap(True)
        self._code_err.hide()

        self._code_submit = QPushButton(self._code_wrap)
        self._code_submit.setObjectName("PrimaryButton")
        self._code_submit.setFixedHeight(44)
        self._code_submit.setCursor(Qt.CursorShape.PointingHandCursor)
        self._code_submit.clicked.connect(self._on_verify_code)

        self._code_actions = QHBoxLayout()
        self._code_actions.setSpacing(10)
        self._code_resend = QPushButton(self._code_wrap)
        self._code_resend.setObjectName("LinkButton")
        self._code_resend.setCursor(Qt.CursorShape.PointingHandCursor)
        self._code_resend.clicked.connect(self._on_resend_code)
        self._code_back = QPushButton(self._code_wrap)
        self._code_back.setObjectName("LinkButton")
        self._code_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self._code_back.clicked.connect(self._back_to_form)
        self._code_actions.addWidget(self._code_resend)
        self._code_actions.addStretch(1)
        self._code_actions.addWidget(self._code_back)

        cw_l.addWidget(self._code_title)
        cw_l.addWidget(self._code_sub)
        cw_l.addSpacing(2)
        cw_l.addWidget(self._code_lbl)
        cw_l.addWidget(self._code_input)
        cw_l.addWidget(self._code_err)
        cw_l.addWidget(self._code_submit)
        cw_l.addLayout(self._code_actions)
        self._code_wrap.hide()
        form_l.addWidget(self._code_wrap)

        self._security_note = QLabel(self._form_card)
        self._security_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form_l.addWidget(self._security_note)
        # Свободное место остаётся внизу, а не раздувает отступы между полями
        form_l.addStretch(1)

        center_wrap.addWidget(self._hero_card)
        center_wrap.addWidget(self._form_card)
        center_wrap.addStretch(1)
        page.addLayout(center_wrap)

        page.addStretch(1)

        # Нижний футер
        footer = QHBoxLayout()
        self._f_copy = QLabel(container)
        self._f_mid = QLabel(container)
        self._f_help = QPushButton(container)
        self._f_help.setObjectName("LinkButton")
        self._f_help.setCursor(Qt.CursorShape.PointingHandCursor)
        self._f_help.clicked.connect(self._on_help_clicked)
        footer.addWidget(self._f_copy)
        footer.addStretch(1)
        footer.addWidget(self._f_mid)
        footer.addStretch(1)
        footer.addWidget(self._f_help)
        page.addLayout(footer)

        # Отправка по Enter
        self._pw_input.returnPressed.connect(self._on_submit)
        self._email_input.returnPressed.connect(self._on_submit)

        self.set_palette(palette)
        self.retranslate()

    def _on_lang_changed(self, lang: str) -> None:
        self._i18n.set_language(lang)
        self.retranslate()

    def _toggle_mode(self) -> None:
        self._mode = "login" if self._mode == "register" else "register"
        self._clear_errors()
        self.retranslate()

    def _toggle_pw_visibility(self) -> None:
        self._show_pw = not self._show_pw
        self._pw_input.setEchoMode(
            QLineEdit.EchoMode.Normal if self._show_pw else QLineEdit.EchoMode.Password
        )

    # --- Вход через Google ---

    def _on_google_clicked(self) -> None:
        if self._busy:
            return
        if not google_auth.is_configured():
            self._show_google_hint()
            return
        self._form_err.hide()
        self._google_cancel = threading.Event()
        self._set_busy(True)
        self._runner.run(
            self._google_sign_in,
            on_success=self._on_auth_success,
            on_error=self._on_google_error,
        )

    def _google_sign_in(self) -> dict[str, Any]:
        """Блокирующий вход в Google — выполняется в фоновом потоке."""
        profile = google_auth.sign_in(cancel_event=self._google_cancel)
        return self._db.login_with_google(profile.email, profile.name, profile.sub)

    def _on_google_cancel(self) -> None:
        """Прерывает ожидание: локальный сервер закроется, браузер можно закрыть."""
        if self._google_cancel is None:
            return
        self._google_cancel.set()
        self._google_cancel_btn.setEnabled(False)
        self._google_cancel_btn.setText(self._i18n.t("auth_google_cancelling"))

    def _set_google_waiting(self) -> None:
        """Показывает на кнопке Google, что ждём браузер, и даёт отменить ожидание."""
        waiting = self._google_cancel is not None
        self._google_cancel_btn.setVisible(waiting)
        if waiting:
            self._google_cancel_btn.setEnabled(True)
            self._google_cancel_btn.setText(self._i18n.t("auth_google_cancel"))
            self._google_btn.setText(self._i18n.t("auth_google_waiting"))
        else:
            self._google_btn.setText(f"G   {self._i18n.t('auth_google_btn')}")

    def _show_google_hint(self) -> None:
        InfoDialog(
            self._i18n.t("auth_google_setup_title"),
            self._i18n.t("auth_google_setup_body"),
            self._i18n.t("ok"),
            self._palette,
            parent=self,
            action_text=self._i18n.t("auth_google_setup_open"),
            action_url="https://console.cloud.google.com/apis/credentials",
        ).exec()

    def _on_google_error(self, err_msg: str) -> None:
        self._google_cancel = None
        self._set_busy(False)
        if "google_not_configured" in err_msg:
            self._show_google_hint()
            return
        # Отменил сам пользователь — это не ошибка, просто возвращаем форму
        if "cancelled_by_user" in err_msg:
            return
        t = self._i18n.t
        # Экран согласия в режиме Testing пускает только Test users
        if "access_denied" in err_msg:
            self._show_error(self._form_err, t("err_google_access_denied"))
            return
        if any(marker in err_msg for marker in ("timeout", "cancelled", "state_mismatch")):
            self._show_error(self._form_err, t("auth_google_cancelled"))
        else:
            self._show_error(self._form_err, t("auth_google_failed"))

    # --- Регистрация с кодом на почту ---

    def _send_code(self, email: str, lang: str) -> str:
        """Фоновая задача: выпускает код и отправляет его письмом."""
        if not mailer.is_configured():
            raise mailer.MailNotConfigured("mail_not_configured")
        code = self._db.issue_email_code(email)
        mailer.send_verification_code(email, code, lang=lang)
        return email

    def _send_signup_code(self, email: str) -> str:
        """Фоновая задача: убеждается, что почта свободна, и отправляет код."""
        if self._db.email_exists(email):
            raise EmailAlreadyExistsError("email_taken")
        return self._send_code(email, self._i18n.lang)

    def _complete_signup(self, pending: dict[str, str], code: str) -> dict[str, Any]:
        """Фоновая задача: проверяет код и создаёт аккаунт."""
        if not self._db.verify_email_code(pending["email"], code):
            raise InvalidVerificationCodeError("code_invalid")
        return self._db.register_user(
            pending["name"], pending["email"], pending["password"], pending.get("lang", "ru")
        )

    def _on_code_sent(self, name: str, email: str, password: str) -> None:
        self._pending_signup = {
            "name": name,
            "email": email,
            "password": password,
            "lang": self._i18n.lang,
        }
        self._code_step = True
        self._code_input.clear()
        self._form_err.hide()
        self._code_err.hide()
        self._set_busy(False)
        self._start_cooldown(EMAIL_CODE_COOLDOWN_SECONDS)
        self._code_input.setFocus()

    def _on_signup_error(self, err_msg: str) -> None:
        self._set_busy(False)
        t = self._i18n.t
        if "email_taken" in err_msg:
            self._show_error(self._email_err, t("err_email_taken"))
        elif "mail_not_configured" in err_msg:
            self._show_error(self._form_err, t("err_mail_not_configured"))
        elif not self._show_code_rate_error(err_msg):
            self._show_error(self._form_err, f"{t('err_email_send_failed')}\n{err_msg}")

    def _on_verify_code(self) -> None:
        if self._busy or self._pending_signup is None:
            return
        self._code_err.hide()
        code = "".join(ch for ch in self._code_input.text() if ch.isdigit())
        if len(code) != 6:
            self._code_err.setText(self._i18n.t("err_code_invalid"))
            self._code_err.show()
            return
        self._set_busy(True)
        self._runner.run(
            self._complete_signup,
            dict(self._pending_signup),
            code,
            on_success=self._on_auth_success,
            on_error=self._on_verify_error,
        )

    def _on_verify_error(self, err_msg: str) -> None:
        self._set_busy(False)
        t = self._i18n.t
        if "code_invalid" in err_msg:
            self._show_error(self._code_err, t("err_code_invalid"))
        elif "email_taken" in err_msg:
            self._show_error(self._form_err, t("err_email_taken"))
        else:
            self._show_error(self._form_err, f"{t('db_error_title')}: {err_msg}")

    def _on_resend_code(self) -> None:
        if self._busy or self._code_cooldown > 0 or self._pending_signup is None:
            return
        self._code_err.hide()
        self._form_err.hide()
        pending = dict(self._pending_signup)
        self._set_busy(True)
        self._runner.run(
            self._send_code,
            pending["email"],
            pending.get("lang", "ru"),
            on_success=self._on_resend_done,
            on_error=self._on_resend_error,
        )

    def _on_resend_done(self, _email: str) -> None:
        self._set_busy(False)
        self._start_cooldown(EMAIL_CODE_COOLDOWN_SECONDS)

    def _on_resend_error(self, err_msg: str) -> None:
        self._set_busy(False)
        if "mail_not_configured" in err_msg:
            self._show_error(self._code_err, self._i18n.t("err_mail_not_configured"))
        elif not self._show_code_rate_error(err_msg):
            self._show_error(self._code_err, self._i18n.t("err_email_send_failed"))

    def _start_cooldown(self, seconds: int) -> None:
        self._code_cooldown = int(seconds)
        self._cooldown_timer.start()
        self._update_resend_label()

    def _tick_cooldown(self) -> None:
        self._code_cooldown = max(0, self._code_cooldown - 1)
        self._update_resend_label()
        if self._code_cooldown == 0:
            self._cooldown_timer.stop()

    def _update_resend_label(self) -> None:
        t = self._i18n.t
        if self._code_cooldown > 0:
            self._code_resend.setText(t("auth_code_resend_in", sec=self._code_cooldown))
            self._code_resend.setEnabled(False)
        else:
            self._code_resend.setText(t("auth_code_resend"))
            self._code_resend.setEnabled(True)

    def _reset_code_step(self) -> None:
        """Убирает шаг с кодом и его таймер."""
        self._code_step = False
        self._pending_signup = None
        self._cooldown_timer.stop()
        self._code_cooldown = 0
        self._code_input.clear()

    def _back_to_form(self) -> None:
        self._reset_code_step()
        self._clear_errors()
        self.retranslate()

    def _on_help_clicked(self) -> None:
        dlg = InfoDialog(
            self._i18n.t("app_name"),
            self._i18n.t("help_disclaimer_body"),
            self._i18n.t("ok"),
            self._palette,
            parent=self,
        )
        dlg.exec()

    @staticmethod
    def _show_error(label: QLabel, text: str) -> None:
        """Показывает текст ошибки под нужным полем."""
        label.setText(text)
        label.show()

    def _show_code_rate_error(self, err_msg: str) -> bool:
        """Показывает серверное ограничение отправки кодов, если оно сработало."""
        label = self._code_err if self._code_step else self._form_err
        if "code_rate_limited" in err_msg:
            self._show_error(label, self._i18n.t("err_code_rate_limited"))
            return True
        seconds = _cooldown_from_error(err_msg)
        if seconds:
            self._show_error(label, self._i18n.t("err_code_cooldown", sec=seconds))
            self._start_cooldown(seconds)
            return True
        return False

    def _clear_errors(self) -> None:
        for lbl in (
            self._name_err,
            self._email_err,
            self._pw_err,
            self._terms_err,
            self._form_err,
            self._code_err,
        ):
            lbl.clear()
            lbl.hide()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._hero_card.set_palette(palette)
        self._form_card.set_palette(palette)
        self._hero_pill.set_palette(palette)
        self._compass.set_palette(palette)
        self._lang_switch.set_palette(palette)

        self._brand_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {palette.text_primary};")
        self._switch_prompt.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._hero_title.setStyleSheet(f"font-size: 30px; font-weight: 700; color: {palette.text_primary};")
        self._hero_sub.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._hero_footer.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")

        num_bg = "rgba(255,255,255,34)" if palette.is_dark else "rgba(255,255,255,215)"
        for num_lbl, st_title, st_desc in self._step_widgets:
            num_lbl.setStyleSheet(
                f"background: {num_bg}; border-radius: 8px; font-size: 11px; font-weight: 700; color: {palette.accent};"
            )
            st_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
            st_desc.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")

        self._form_title.setStyleSheet(f"font-size: 22px; font-weight: 700; color: {palette.text_primary};")
        self._form_sub.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._div_left.setStyleSheet(f"color: {palette.input_border};")
        self._div_right.setStyleSheet(f"color: {palette.input_border};")
        self._div_lbl.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")

        for lbl in (self._name_lbl, self._email_lbl, self._pw_lbl):
            lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_primary};")

        self._pw_hint.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._security_note.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")

        self._code_title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {palette.text_primary};")
        self._code_sub.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._code_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_primary};")
        self._code_input.setStyleSheet(
            f"""
            QLineEdit {{
                background: {palette.input_bg};
                border: 1px solid {palette.input_border};
                border-radius: 12px;
                padding: 10px 14px;
                font-size: 22px;
                font-weight: 700;
                letter-spacing: 8px;
                color: {palette.text_primary};
            }}
            QLineEdit:focus {{
                border: 1.5px solid {palette.input_focus_border};
            }}
            """
        )
        self._code_err.setStyleSheet(f"font-size: 11px; color: {palette.danger}; font-weight: 500;")
        for err_lbl in (self._name_err, self._email_err, self._pw_err, self._terms_err, self._form_err):
            err_lbl.setStyleSheet(f"font-size: 11px; color: {palette.danger}; font-weight: 500;")

        self._f_copy.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._f_mid.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")

    def retranslate(self) -> None:
        t = self._i18n.t
        is_reg = self._mode == "register"

        self._lang_switch.set_selected(self._i18n.lang, emit=False)
        self._switch_prompt.setText(t("auth_already_have") if is_reg else t("auth_no_account"))
        self._switch_btn.setText(f"{t('auth_login_btn')} →" if is_reg else f"{t('auth_register_btn')} →")

        self._hero_pill.setText(f"✦  {t('auth_hero_pill')}")
        self._hero_title.setText(t("auth_hero_title"))
        self._hero_sub.setText(t("auth_hero_subtitle"))
        steps_keys = [
            ("auth_step1_title", "auth_step1_desc"),
            ("auth_step2_title", "auth_step2_desc"),
            ("auth_step3_title", "auth_step3_desc"),
        ]
        for idx, (_num, st_t, st_d) in enumerate(self._step_widgets):
            tk, dk = steps_keys[idx]
            st_t.setText(t(tk))
            st_d.setText(t(dk))
        self._hero_footer.setText(t("auth_hero_footer"))

        code_step = self._code_step
        pending_email = (self._pending_signup or {}).get("email", "")
        # В шаге с кодом заголовок и подпись живут внутри блока кода
        self._form_title.setVisible(not code_step)
        self._form_sub.setVisible(not code_step)
        if not code_step:
            self._form_title.setText(t("auth_create_title") if is_reg else t("auth_login_title"))
            self._form_sub.setText(t("auth_create_subtitle") if is_reg else t("auth_login_subtitle"))
        self._set_google_waiting()
        self._div_lbl.setText(t("auth_or"))

        # В шаге с кодом прячем поля формы и кнопку Google
        for w in (
            self._google_btn,
            self._div_left,
            self._div_lbl,
            self._div_right,
            self._email_lbl,
            self._email_input,
            self._pw_lbl,
            self._pw_input,
            self._pw_eye_btn,
        ):
            w.setVisible(not code_step)

        self._code_wrap.setVisible(code_step)
        self._code_title.setText(t("auth_code_title"))
        self._code_sub.setText(t("auth_code_subtitle", email=pending_email))
        self._code_lbl.setText(t("auth_code_label"))
        self._code_input.setPlaceholderText(t("auth_code_placeholder"))
        self._code_submit.setText(t("auth_code_submit"))
        self._code_back.setText(t("auth_code_back"))
        self._update_resend_label()

        self._name_wrap.setVisible(is_reg and not code_step)
        self._name_lbl.setText(t("auth_name_label"))
        self._name_input.setPlaceholderText(t("auth_name_placeholder"))

        self._email_lbl.setText(t("auth_email_label"))
        self._email_input.setPlaceholderText(t("auth_email_placeholder"))

        self._pw_lbl.setText(t("auth_password_label"))
        self._pw_input.setPlaceholderText(
            t("auth_password_placeholder") if is_reg else t("auth_password_login_placeholder")
        )
        self._pw_hint.setText(t("auth_password_hint"))
        self._pw_hint.setVisible(is_reg and not code_step)

        self._terms_cb.setText(t("auth_terms_checkbox"))
        self._terms_cb.setVisible(is_reg and not code_step)
        self._remember_cb.setText(t("auth_remember_checkbox"))
        self._remember_cb.setVisible((not is_reg) and not code_step)

        self._submit_btn.setVisible(not code_step)
        self._submit_btn.setText(
            f"{t('auth_submit_register')} →" if is_reg else f"{t('auth_submit_login')} →"
        )
        self._security_note.setVisible(not code_step)
        self._security_note.setText(f"🔒  {t('auth_security_note')}")

        self._f_copy.setText(t("copyright"))
        self._f_mid.setText(t("app_footer_tagline"))
        self._f_help.setText(f"{t('need_help')} ↗")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._submit_btn.setEnabled(not busy)
        self._google_btn.setEnabled(not busy)
        self._code_submit.setEnabled(not busy)
        if busy:
            self._submit_btn.setText(self._i18n.t("loading"))
            self._code_submit.setText(self._i18n.t("auth_code_checking"))
            self._set_google_waiting()
        else:
            self.retranslate()

    def _on_submit(self) -> None:
        if self._busy:
            return
        self._clear_errors()
        t = self._i18n.t

        name = self._name_input.text()
        email = self._email_input.text()
        password = self._pw_input.text()

        if self._mode == "register":
            errors = validate_registration_fields(
                name, email, password, self._terms_cb.isChecked()
            )
            if errors:
                if "name" in errors:
                    self._name_err.setText(t(errors["name"]))
                    self._name_err.show()
                if "email" in errors:
                    self._email_err.setText(t(errors["email"]))
                    self._email_err.show()
                if "password" in errors:
                    self._pw_err.setText(t(errors["password"]))
                    self._pw_err.show()
                if "terms" in errors:
                    self._terms_err.setText(t(errors["terms"]))
                    self._terms_err.show()
                return

            self._set_busy(True)
            self._runner.run(
                self._send_signup_code,
                email.strip().lower(),
                on_success=lambda sent_email: self._on_code_sent(
                    name.strip(), sent_email, password
                ),
                on_error=self._on_signup_error,
            )
        else:
            errors = validate_login_fields(email, password)
            if errors:
                if "email" in errors:
                    self._email_err.setText(t(errors["email"]))
                    self._email_err.show()
                if "password" in errors:
                    self._pw_err.setText(t(errors["password"]))
                    self._pw_err.show()
                return

            self._set_busy(True)
            remember = self._remember_cb.isChecked()
            self._runner.run(
                self._db.authenticate_user,
                email,
                password,
                remember,
                on_success=self._on_auth_success,
                on_error=self._on_auth_error,
            )

    def _on_auth_success(self, payload: dict[str, Any]) -> None:
        self._google_cancel = None
        self._reset_code_step()
        self._set_busy(False)
        token = payload.get("token")
        if token:
            save_local_session_token(str(token))
        self._pw_input.clear()
        self.authenticated.emit(payload)

    def _on_auth_error(self, err_msg: str) -> None:
        self._set_busy(False)
        t = self._i18n.t
        if "email_taken" in err_msg:
            self._email_err.setText(t("err_email_taken"))
            self._email_err.show()
        elif "login_failed" in err_msg:
            self._form_err.setText(t("err_login_failed"))
            self._form_err.show()
        else:
            self._form_err.setText(f"{t('db_error_title')}: {err_msg}")
            self._form_err.show()
