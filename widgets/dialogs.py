"""Стеклянные модальные диалоги с плавным появлением (QPropertyAnimation)."""

from __future__ import annotations

import datetime as dt
from typing import Any

from PySide6.QtCore import QDate, QEasingCurve, QPropertyAnimation, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QShowEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from compass_planner import (
    ONBOARDING_GOALS,
    ONBOARDING_INTERESTS,
    get_interest_next_step,
    should_reduce_motion,
)
from i18n import I18nManager
from test_engine import evaluate_test, get_test_questions, normalize_answers
from theme import ThemePalette, detect_system_reduce_motion
from widgets.glass_card import GlassCard, PillBadge
from widgets.progress_bar import CompassProgressBar


_USER_REDUCE_ANIMATIONS = False


def set_dialog_reduced_motion(user_reduce_animations: bool) -> None:
    """Обновляет глобальный флаг уменьшения анимаций для модальных диалогов."""
    global _USER_REDUCE_ANIMATIONS
    _USER_REDUCE_ANIMATIONS = bool(user_reduce_animations)


def is_dialog_motion_reduced() -> bool:
    """Возвращает True, если анимации отключены пользователем или системой."""
    return should_reduce_motion(_USER_REDUCE_ANIMATIONS, detect_system_reduce_motion())


class FadeGlassDialog(QDialog):
    """Базовый модальный диалог в стиле Liquid Glass с анимацией плавного появления."""

    def __init__(
        self,
        palette: ThemePalette,
        width: int = 480,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._reduced_motion = is_dialog_motion_reduced()
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumWidth(width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        self._card = GlassCard(palette, variant="default", radius=24, hoverable=False, parent=self)
        outer.addWidget(self._card)

        self.body_layout = QVBoxLayout(self._card)
        self.body_layout.setContentsMargins(26, 24, 26, 24)
        self.body_layout.setSpacing(14)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(190)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def showEvent(self, event: QShowEvent) -> None:
        if self._reduced_motion:
            self.setWindowOpacity(1.0)
            super().showEvent(event)
            return
        self.setWindowOpacity(0.0)
        super().showEvent(event)
        self._fade_anim.stop()
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.start()


class InfoDialog(FadeGlassDialog):
    """Информационный диалог (например, сообщение «скоро» для Google или подтверждения)."""

    def __init__(
        self,
        title: str,
        message: str,
        ok_text: str,
        palette: ThemePalette,
        parent: QWidget | None = None,
        action_text: str = "",
        action_url: str = "",
    ) -> None:
        super().__init__(palette, width=440, parent=parent)
        title_lbl = QLabel(title, self._card)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(title_lbl)

        msg_lbl = QLabel(message, self._card)
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary}; line-height: 1.4;")
        self.body_layout.addWidget(msg_lbl)

        # Необязательная кнопка-ссылка: открывает нужную страницу в браузере
        if action_text and action_url:
            action_btn = QPushButton(action_text, self._card)
            action_btn.setObjectName("GlassButton")
            action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            action_btn.setFixedHeight(38)
            action_btn.clicked.connect(
                lambda: QDesktopServices.openUrl(QUrl(action_url))
            )
            self.body_layout.addWidget(action_btn)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        ok_btn = QPushButton(ok_text, self._card)
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        self.body_layout.addLayout(btn_row)


class ConfirmDialog(FadeGlassDialog):
    """Диалог подтверждения опасного действия."""

    def __init__(
        self,
        title: str,
        message: str,
        confirm_text: str,
        cancel_text: str,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=430, parent=parent)
        t_lbl = QLabel(title, self._card)
        t_lbl.setWordWrap(True)
        t_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(t_lbl)

        m_lbl = QLabel(message, self._card)
        m_lbl.setWordWrap(True)
        m_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self.body_layout.addWidget(m_lbl)

        row = QHBoxLayout()
        row.addStretch(1)
        c_btn = QPushButton(cancel_text, self._card)
        c_btn.setObjectName("GlassButton")
        c_btn.clicked.connect(self.reject)
        ok_btn = QPushButton(confirm_text, self._card)
        ok_btn.setObjectName("DangerButton")
        ok_btn.clicked.connect(self.accept)
        row.addWidget(c_btn)
        row.addWidget(ok_btn)
        self.body_layout.addLayout(row)


class AddInterestDialog(FadeGlassDialog):
    """Диалог добавления нового интереса."""

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=460, parent=parent)
        self._i18n = i18n

        t_lbl = QLabel(i18n.t("dlg_add_interest_title"), self._card)
        t_lbl.setStyleSheet(f"font-size: 19px; font-weight: 700; color: {palette.text_primary};")
        s_lbl = QLabel(i18n.t("dlg_add_interest_sub"), self._card)
        s_lbl.setWordWrap(True)
        s_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self.body_layout.addWidget(t_lbl)
        self.body_layout.addWidget(s_lbl)

        self.body_layout.addWidget(self._field_label(i18n.t("dlg_interest_name")))
        self.title_input = QLineEdit(self._card)
        self.title_input.setPlaceholderText(i18n.t("dlg_interest_name_ph"))
        self.body_layout.addWidget(self.title_input)

        self.err_lbl = QLabel("", self._card)
        self.err_lbl.setStyleSheet(f"color: {palette.danger}; font-size: 12px;")
        self.err_lbl.hide()
        self.body_layout.addWidget(self.err_lbl)

        self.body_layout.addWidget(self._field_label(i18n.t("dlg_interest_desc")))
        self.desc_input = QTextEdit(self._card)
        self.desc_input.setPlaceholderText(i18n.t("dlg_interest_desc_ph"))
        self.desc_input.setFixedHeight(78)
        self.body_layout.addWidget(self.desc_input)

        row_combos = QHBoxLayout()
        row_combos.setSpacing(12)

        col1 = QVBoxLayout()
        col1.addWidget(self._field_label(i18n.t("dlg_interest_level")))
        self.level_combo = QComboBox(self._card)
        self.level_combo.addItem(i18n.t("explore_level_exploring"), "exploring")
        self.level_combo.addItem(i18n.t("explore_level_growing"), "growing")
        self.level_combo.addItem(i18n.t("explore_level_high"), "high")
        col1.addWidget(self.level_combo)

        col2 = QVBoxLayout()
        col2.addWidget(self._field_label(i18n.t("dlg_interest_color")))
        self.color_combo = QComboBox(self._card)
        for key, label in [
            ("mint", "Mint"),
            ("yellow", "Warm Sand"),
            ("lavender", "Lavender"),
            ("teal", "Teal"),
            ("peach", "Peach"),
            ("indigo", "Indigo"),
        ]:
            self.color_combo.addItem(label, key)
        col2.addWidget(self.color_combo)

        row_combos.addLayout(col1, 1)
        row_combos.addLayout(col2, 1)
        self.body_layout.addLayout(row_combos)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton(i18n.t("cancel"), self._card)
        cancel_btn.setObjectName("GlassButton")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(i18n.t("save"), self._card)
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        self.body_layout.addLayout(btns)

    def _field_label(self, text: str) -> QLabel:
        lbl = QLabel(text, self._card)
        lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {self._palette.text_secondary};")
        return lbl

    def _on_save(self) -> None:
        if not self.title_input.text().strip():
            self.err_lbl.setText(self._i18n.t("dlg_interest_name_ph"))
            self.err_lbl.show()
            return
        self.accept()

    def values(self) -> dict[str, str]:
        return {
            "title": self.title_input.text().strip(),
            "desc": self.desc_input.toPlainText().strip(),
            "level_key": str(self.level_combo.currentData()),
            "accent_color": str(self.color_combo.currentData()),
        }


class ExploreInterestDialog(FadeGlassDialog):
    """Диалог прохождения очередного шага по выбранному интересу."""

    def __init__(
        self,
        interest: dict[str, Any],
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=470, parent=parent)
        lang = i18n.lang
        title = interest["title_kk"] if lang == "kk" else interest["title_ru"]
        desc = interest["desc_kk"] if lang == "kk" else interest["desc_ru"]

        badge = PillBadge(i18n.t("dlg_explore_title"), palette, tone="mint", parent=self._card)
        self.body_layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)

        t_lbl = QLabel(title, self._card)
        t_lbl.setWordWrap(True)
        t_lbl.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(t_lbl)

        d_lbl = QLabel(desc, self._card)
        d_lbl.setWordWrap(True)
        d_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self.body_layout.addWidget(d_lbl)

        step_lbl = QLabel(
            i18n.t(
                "dlg_explore_step",
                cur=interest["progress_current"],
                total=interest["progress_total"],
                exp=interest["experiments_count"],
            ),
            self._card,
        )
        step_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.accent};")
        self.body_layout.addWidget(step_lbl)

        pbar = CompassProgressBar(palette, height=7, parent=self._card)
        pbar.set_progress(int(interest["progress_current"]), int(interest["progress_total"]), animate=False)
        self.body_layout.addWidget(pbar)

        prompt_lbl = QLabel(i18n.t("dlg_explore_prompt"), self._card)
        prompt_lbl.setWordWrap(True)
        prompt_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self.body_layout.addWidget(prompt_lbl)

        row = QHBoxLayout()
        row.addStretch(1)
        close_btn = QPushButton(i18n.t("close"), self._card)
        close_btn.setObjectName("GlassButton")
        close_btn.clicked.connect(self.reject)
        adv_btn = QPushButton(i18n.t("dlg_explore_advance"), self._card)
        adv_btn.setObjectName("PrimaryButton")
        adv_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        row.addWidget(adv_btn)
        self.body_layout.addLayout(row)


class TestRunnerDialog(FadeGlassDialog):
    """Интерактивный раннер теста с 4 механиками: сценарий, дилемма, слайдер и мультивыбор."""

    def __init__(
        self,
        test_data: dict[str, Any],
        i18n: I18nManager,
        palette: ThemePalette,
        restart: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=600, parent=parent)
        self._test = test_data
        self._i18n = i18n
        self._lang = i18n.lang
        self._slug = str(test_data.get("slug", "discover_interests"))
        self._questions = get_test_questions(self._slug)
        total = len(self._questions)

        self._answers: dict[str, Any] = (
            {} if restart else normalize_answers(test_data.get("answers_json"), total)
        )
        raw_idx = 0 if restart else int(test_data.get("current_question", 0))
        self._idx = max(0, min(raw_idx, total - 1))
        self.completed = False
        self._step_anim: QPropertyAnimation | None = None

        # Верхний заголовок + бейдж формата
        hdr = QHBoxLayout()
        title = test_data["title_kk"] if self._lang == "kk" else test_data["title_ru"]
        self._title_lbl = QLabel(title, self._card)
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {palette.text_primary};")
        self._type_pill = PillBadge("", palette, tone="lavender", parent=self._card)
        hdr.addWidget(self._title_lbl, 1)
        hdr.addWidget(self._type_pill)
        self.body_layout.addLayout(hdr)

        self._step_lbl = QLabel("", self._card)
        self._step_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.accent};")
        self.body_layout.addWidget(self._step_lbl)

        self._pbar = CompassProgressBar(palette, height=6, parent=self._card)
        self.body_layout.addWidget(self._pbar)

        # Контейнер вопроса с плавной сменой прозрачности
        self._stage = QWidget(self._card)
        self._stage_layout = QVBoxLayout(self._stage)
        self._stage_layout.setContentsMargins(0, 4, 0, 4)
        self._stage_layout.setSpacing(12)
        self.body_layout.addWidget(self._stage)

        # Нижние кнопки навигации
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self._pause_btn = QPushButton(i18n.t("dlg_test_pause"), self._card)
        self._pause_btn.setObjectName("GlassButton")
        self._pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pause_btn.clicked.connect(self._on_pause)

        self._prev_btn = QPushButton(f"← {i18n.t('dlg_test_prev')}", self._card)
        self._prev_btn.setObjectName("GlassButton")
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.clicked.connect(self._on_prev)

        self._next_btn = QPushButton(i18n.t("dlg_test_next"), self._card)
        self._next_btn.setObjectName("PrimaryButton")
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.clicked.connect(self._on_next)

        btn_row.addWidget(self._pause_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self._prev_btn)
        btn_row.addWidget(self._next_btn)
        self.body_layout.addLayout(btn_row)

        self._render_question(animate=False)

    def _clear_stage(self) -> None:
        while self._stage_layout.count():
            item = self._stage_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                sub = item.layout()
                while sub.count():
                    si = sub.takeAt(0)
                    if si.widget() is not None:
                        si.widget().deleteLater()

    def _option_btn_style(self, selected: bool, radius: int = 14) -> str:
        p = self._palette
        if selected:
            bg = p.accent_soft
            border = p.accent
            fg = p.text_primary
            weight = "600"
        else:
            bg = "rgba(255,255,255,16)" if p.is_dark else "rgba(255,255,255,205)"
            border = p.input_border
            fg = p.text_primary
            weight = "500"
        return f"""
            QPushButton {{
                background: {bg};
                border: 1.5px solid {border};
                border-radius: {radius}px;
                padding: 12px 16px;
                font-size: 13px;
                font-weight: {weight};
                color: {fg};
                text-align: left;
            }}
            QPushButton:hover {{
                border-color: {p.accent};
            }}
        """

    def _render_question(self, animate: bool = True) -> None:
        self._clear_stage()
        q = self._questions[self._idx]
        total = len(self._questions)
        q_type = str(q.get("type", "scenario"))
        t = self._i18n.t

        tone_map = {
            "scenario": "mint",
            "dilemma": "yellow",
            "slider": "lavender",
            "multiselect": "peach",
        }
        self._type_pill.set_tone(tone_map.get(q_type, "lavender"))
        self._type_pill.setText(t(f"dlg_test_type_{q_type}"))
        self._step_lbl.setText(t("dlg_test_question", cur=self._idx + 1, total=total))
        self._pbar.set_progress(self._idx + 1, total, animate=not self._reduced_motion)

        # Контекст для сценария
        if q_type == "scenario":
            ctx = q.get("context_kk" if self._lang == "kk" else "context_ru", "")
            if ctx:
                ctx_card = GlassCard(self._palette, variant="mint", radius=16, hoverable=False, with_shadow=False, parent=self._stage)
                cl = QVBoxLayout(ctx_card)
                cl.setContentsMargins(16, 12, 16, 12)
                c_lbl = QLabel(ctx, ctx_card)
                c_lbl.setWordWrap(True)
                c_lbl.setStyleSheet(f"font-size: 13px; color: {self._palette.text_secondary};")
                cl.addWidget(c_lbl)
                self._stage_layout.addWidget(ctx_card)

        q_lbl = QLabel(q["kk"] if self._lang == "kk" else q["ru"], self._stage)
        q_lbl.setWordWrap(True)
        q_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {self._palette.text_primary};")
        self._stage_layout.addWidget(q_lbl)

        key = str(self._idx)
        if q_type == "scenario":
            self._render_scenario(q, key)
        elif q_type == "dilemma":
            self._render_dilemma(q, key)
        elif q_type == "slider":
            self._render_slider(q, key)
        elif q_type == "multiselect":
            self._render_multiselect(q, key)

        self._prev_btn.setVisible(self._idx > 0)
        is_last = self._idx >= total - 1
        self._next_btn.setText(
            f"{t('dlg_test_finish')} →" if is_last else f"{t('dlg_test_next')} →"
        )
        self._sync_next_enabled()

        if animate and not self._reduced_motion:
            eff = QGraphicsOpacityEffect(self._stage)
            self._stage.setGraphicsEffect(eff)
            anim = QPropertyAnimation(eff, b"opacity", self)
            anim.setDuration(180)
            anim.setStartValue(0.2)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.finished.connect(lambda: self._stage.setGraphicsEffect(None))
            anim.start()
            self._step_anim = anim

    def _render_scenario(self, q: dict[str, Any], key: str) -> None:
        opts = q["options_kk"] if self._lang == "kk" else q["options_ru"]
        if key not in self._answers or not isinstance(self._answers[key], int):
            self._answers[key] = 0
        current = int(self._answers[key])

        buttons: list[QPushButton] = []

        def _pick(choice_idx: int) -> None:
            self._answers[key] = choice_idx
            for i, b in enumerate(buttons):
                b.setStyleSheet(self._option_btn_style(i == choice_idx, 14))
            self._sync_next_enabled()

        for i, text in enumerate(opts):
            btn = QPushButton(f"{'●' if i == current else '○'}   {text}", self._stage)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(self._option_btn_style(i == current, 14))
            btn.clicked.connect(lambda _c=False, idx=i: (
                _pick(idx),
                [b.setText(f"{'●' if j == idx else '○'}   {opts[j]}") for j, b in enumerate(buttons)],
            ))
            buttons.append(btn)
            self._stage_layout.addWidget(btn)

    def _render_dilemma(self, q: dict[str, Any], key: str) -> None:
        opts = q["options_kk"] if self._lang == "kk" else q["options_ru"]
        if key not in self._answers or not isinstance(self._answers[key], int):
            self._answers[key] = 0
        current = int(self._answers[key])

        row = QHBoxLayout()
        row.setSpacing(12)
        cards: list[QPushButton] = []

        def _pick(choice_idx: int) -> None:
            self._answers[key] = choice_idx
            for i, c in enumerate(cards):
                c.setStyleSheet(self._dilemma_style(i == choice_idx))
            self._sync_next_enabled()

        for i in range(min(2, len(opts))):
            btn = QPushButton(opts[i], self._stage)
            btn.setMinimumHeight(112)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(self._dilemma_style(i == current))
            btn.clicked.connect(lambda _c=False, idx=i: _pick(idx))
            cards.append(btn)

        vs_lbl = QLabel(self._i18n.t("dlg_test_dilemma_vs"), self._stage)
        vs_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vs_lbl.setFixedSize(42, 42)
        vs_lbl.setStyleSheet(
            f"background: {self._palette.pill_bg}; border-radius: 21px; "
            f"font-size: 11px; font-weight: 700; color: {self._palette.text_secondary};"
        )

        row.addWidget(cards[0], 1)
        row.addWidget(vs_lbl, alignment=Qt.AlignmentFlag.AlignVCenter)
        if len(cards) > 1:
            row.addWidget(cards[1], 1)
        self._stage_layout.addLayout(row)

    def _dilemma_style(self, selected: bool) -> str:
        p = self._palette
        bg = p.card_yellow_top if selected else ("rgba(255,255,255,16)" if p.is_dark else "rgba(255,255,255,210)")
        border = p.accent if selected else p.input_border
        return f"""
            QPushButton {{
                background: {bg};
                border: 2px solid {border};
                border-radius: 18px;
                padding: 16px;
                font-size: 14px;
                font-weight: {"700" if selected else "500"};
                color: {p.text_primary};
                text-align: center;
            }}
            QPushButton:hover {{
                border-color: {p.accent};
            }}
        """

    def _render_slider(self, q: dict[str, Any], key: str) -> None:
        if key not in self._answers or not isinstance(self._answers[key], int):
            self._answers[key] = 3
        val = max(1, min(5, int(self._answers[key])))
        self._answers[key] = val

        card = GlassCard(self._palette, variant="lavender", radius=18, hoverable=False, with_shadow=False, parent=self._stage)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 18, 20, 18)
        cl.setSpacing(12)

        desc_lbl = QLabel(self._i18n.t(f"dlg_test_slider_{val}"), card)
        desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {self._palette.accent};")
        cl.addWidget(desc_lbl)

        slider = QSlider(Qt.Orientation.Horizontal, card)
        slider.setRange(1, 5)
        slider.setSingleStep(1)
        slider.setPageStep(1)
        slider.setValue(val)
        slider.setStyleSheet(
            f"""
            QSlider::groove:horizontal {{
                height: 8px;
                border-radius: 4px;
                background: {"rgba(255,255,255,35)" if self._palette.is_dark else "rgba(63,107,85,35)"};
            }}
            QSlider::sub-page:horizontal {{
                background: {self._palette.accent};
                border-radius: 4px;
            }}
            QSlider::handle:horizontal {{
                background: #FFFFFF;
                border: 2.5px solid {self._palette.accent};
                width: 20px;
                height: 20px;
                margin: -7px 0;
                border-radius: 10px;
            }}
            """
        )
        cl.addWidget(slider)

        # Кликабельные числовые пилюли 1..5
        nums_row = QHBoxLayout()
        num_btns: list[QPushButton] = []

        def _update_val(new_v: int) -> None:
            self._answers[key] = new_v
            desc_lbl.setText(self._i18n.t(f"dlg_test_slider_{new_v}"))
            for idx_b, b in enumerate(num_btns):
                active = (idx_b + 1) == new_v
                b.setStyleSheet(
                    f"background: {self._palette.accent if active else 'transparent'}; "
                    f"color: {'#FFFFFF' if active else self._palette.text_secondary}; "
                    f"border-radius: 12px; border: 1px solid {self._palette.input_border}; "
                    f"font-size: 12px; font-weight: 700;"
                )

        for n in range(1, 6):
            nb = QPushButton(str(n), card)
            nb.setFixedSize(28, 24)
            nb.setCursor(Qt.CursorShape.PointingHandCursor)
            nb.clicked.connect(lambda _c=False, v=n: slider.setValue(v))
            num_btns.append(nb)
            nums_row.addWidget(nb)
            if n < 5:
                nums_row.addStretch(1)

        slider.valueChanged.connect(_update_val)
        _update_val(val)
        cl.addLayout(nums_row)

        poles = QHBoxLayout()
        left_p = QLabel(q["min_label_kk" if self._lang == "kk" else "min_label_ru"], card)
        right_p = QLabel(q["max_label_kk" if self._lang == "kk" else "max_label_ru"], card)
        left_p.setStyleSheet(f"font-size: 11px; color: {self._palette.text_muted};")
        right_p.setStyleSheet(f"font-size: 11px; color: {self._palette.text_muted};")
        right_p.setAlignment(Qt.AlignmentFlag.AlignRight)
        poles.addWidget(left_p, 1)
        poles.addWidget(right_p, 1)
        cl.addLayout(poles)

        self._stage_layout.addWidget(card)

    def _render_multiselect(self, q: dict[str, Any], key: str) -> None:
        opts = q["options_kk"] if self._lang == "kk" else q["options_ru"]
        max_sel = int(q.get("max_select", 3))
        raw = self._answers.get(key)
        selected: list[int] = list(raw) if isinstance(raw, list) else []
        self._answers[key] = selected

        hint_lbl = QLabel(
            self._i18n.t("dlg_test_multiselect_hint", max=max_sel, count=len(selected)),
            self._stage,
        )
        hint_lbl.setStyleSheet(f"font-size: 12px; color: {self._palette.text_secondary};")
        self._stage_layout.addWidget(hint_lbl)

        grid_w = QWidget(self._stage)
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        btns: list[QPushButton] = []

        def _toggle(idx: int) -> None:
            cur_list = list(self._answers.get(key) or [])
            if idx in cur_list:
                cur_list.remove(idx)
            else:
                if len(cur_list) >= max_sel:
                    cur_list.pop(0)
                cur_list.append(idx)
            self._answers[key] = cur_list
            for i, b in enumerate(btns):
                is_on = i in cur_list
                b.setStyleSheet(self._option_btn_style(is_on, 14))
                b.setText(f"{'✓' if is_on else '+'}   {opts[i]}")
            hint_lbl.setText(
                self._i18n.t("dlg_test_multiselect_hint", max=max_sel, count=len(cur_list))
            )
            self._sync_next_enabled()

        for i, text in enumerate(opts):
            is_on = i in selected
            btn = QPushButton(f"{'✓' if is_on else '+'}   {text}", grid_w)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(self._option_btn_style(is_on, 14))
            btn.clicked.connect(lambda _c=False, idx=i: _toggle(idx))
            btns.append(btn)
            r, c = divmod(i, 2)
            grid.addWidget(btn, r, c)

        self._stage_layout.addWidget(grid_w)

    def _sync_next_enabled(self) -> None:
        q = self._questions[self._idx]
        key = str(self._idx)
        if q.get("type") == "multiselect":
            sel = self._answers.get(key)
            self._next_btn.setEnabled(isinstance(sel, list) and len(sel) >= 1)
        else:
            self._next_btn.setEnabled(True)

    def _on_prev(self) -> None:
        if self._idx > 0:
            self._idx -= 1
            self._render_question(animate=True)

    def _on_pause(self) -> None:
        self.completed = False
        self.accept()

    def _on_next(self) -> None:
        if self._idx < len(self._questions) - 1:
            self._idx += 1
            self._render_question(animate=True)
        else:
            self.completed = True
            self.accept()

    def result_payload(self) -> dict[str, Any]:
        eval_res = evaluate_test(self._slug, self._answers) if self.completed else {}
        summary_ru = (
            f"{eval_res['archetype_title_ru']}: {eval_res['archetype_desc_ru']}"
            if self.completed
            else ""
        )
        summary_kk = (
            f"{eval_res['archetype_title_kk']}: {eval_res['archetype_desc_kk']}"
            if self.completed
            else ""
        )
        return {
            "current_question": self._idx,
            "answers": self._answers,
            "completed": self.completed,
            "result_ru": summary_ru,
            "result_kk": summary_kk,
        }


class TestResultDialog(FadeGlassDialog):
    """Окно результата теста: архетип, шкалы качеств и конкретные мини-эксперименты."""

    addExperimentRequested = Signal(dict)

    def __init__(
        self,
        test_data: dict[str, Any],
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=580, parent=parent)
        self.retake_requested = False
        lang = i18n.lang
        t = i18n.t
        slug = str(test_data.get("slug", "discover_interests"))
        eval_res = evaluate_test(slug, test_data.get("answers_json"))

        title = test_data["title_kk"] if lang == "kk" else test_data["title_ru"]
        badge = PillBadge(t("dlg_test_result_title"), palette, tone="lavender", parent=self._card)
        self.body_layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)

        t_lbl = QLabel(title, self._card)
        t_lbl.setWordWrap(True)
        t_lbl.setStyleSheet(f"font-size: 16px; font-weight: 600; color: {palette.text_secondary};")
        self.body_layout.addWidget(t_lbl)

        # Карточка архетипа
        arch_card = GlassCard(palette, variant="lavender", radius=20, hoverable=False, with_shadow=False, parent=self._card)
        al = QVBoxLayout(arch_card)
        al.setContentsMargins(20, 16, 20, 16)
        al.setSpacing(6)
        arch_sub = QLabel(f"✦  {t('dlg_test_archetype_lbl').upper()}", arch_card)
        arch_sub.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {palette.accent};")
        arch_title = QLabel(
            eval_res["archetype_title_kk"] if lang == "kk" else eval_res["archetype_title_ru"],
            arch_card,
        )
        arch_title.setStyleSheet(f"font-size: 21px; font-weight: 700; color: {palette.text_primary};")
        arch_desc = QLabel(
            eval_res["archetype_desc_kk"] if lang == "kk" else eval_res["archetype_desc_ru"],
            arch_card,
        )
        arch_desc.setWordWrap(True)
        arch_desc.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        al.addWidget(arch_sub)
        al.addWidget(arch_title)
        al.addWidget(arch_desc)
        self.body_layout.addWidget(arch_card)

        # Шкалы 4 ведущих качеств
        traits_hdr = QLabel(t("dlg_test_traits_lbl"), self._card)
        traits_hdr.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(traits_hdr)

        bar_colors = ["#3F6B55", "#7C64B8", "#C99A3B", "#2C7373"]
        for i, trait_key in enumerate(eval_res["top_traits"]):
            pct = int(eval_res["trait_scores"][trait_key])
            row = QHBoxLayout()
            row.setSpacing(10)
            lbl = QLabel(t(f"trait_{trait_key}"), self._card)
            lbl.setFixedWidth(120)
            lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_secondary};")
            bar = CompassProgressBar(palette, color_hex=bar_colors[i % len(bar_colors)], height=7, parent=self._card)
            bar.set_progress(pct, 100, animate=True)
            pct_lbl = QLabel(f"{pct}%", self._card)
            pct_lbl.setFixedWidth(36)
            pct_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
            pct_lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {palette.text_primary};")
            row.addWidget(lbl)
            row.addWidget(bar, 1)
            row.addWidget(pct_lbl)
            self.body_layout.addLayout(row)

        # Рекомендованные 15-минутные мини-эксперименты
        exp_hdr = QLabel(t("dlg_test_experiments_lbl"), self._card)
        exp_hdr.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(exp_hdr)

        for exp in eval_res["experiments"]:
            ec = GlassCard(palette, variant="mint", radius=16, hoverable=False, with_shadow=False, parent=self._card)
            el = QHBoxLayout(ec)
            el.setContentsMargins(14, 12, 14, 12)
            el.setSpacing(12)
            tc = QVBoxLayout()
            tc.setSpacing(2)
            et = QLabel(exp["title_kk"] if lang == "kk" else exp["title_ru"], ec)
            et.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
            ed = QLabel(exp["desc_kk"] if lang == "kk" else exp["desc_ru"], ec)
            ed.setWordWrap(True)
            ed.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")
            tc.addWidget(et)
            tc.addWidget(ed)

            add_btn = QPushButton(t("dlg_test_add_experiment"), ec)
            add_btn.setObjectName("GlassButton")
            add_btn.setCursor(Qt.CursorShape.PointingHandCursor)

            def _on_add(btn_ref: QPushButton = add_btn, exp_data: dict[str, Any] = exp) -> None:
                btn_ref.setText(t("dlg_test_added_experiment"))
                btn_ref.setEnabled(False)
                self.addExperimentRequested.emit(exp_data)

            add_btn.clicked.connect(lambda _c=False, fn=_on_add: fn())
            el.addLayout(tc, 1)
            el.addWidget(add_btn, alignment=Qt.AlignmentFlag.AlignVCenter)
            self.body_layout.addWidget(ec)

        compass_note = QLabel(t("dlg_test_compass_updated"), self._card)
        compass_note.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {palette.accent};")
        self.body_layout.addWidget(compass_note)

        row = QHBoxLayout()
        retake_btn = QPushButton(t("dlg_test_retake"), self._card)
        retake_btn.setObjectName("GlassButton")
        retake_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        retake_btn.clicked.connect(self._on_retake)

        ok_btn = QPushButton(t("close"), self._card)
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)

        row.addWidget(retake_btn)
        row.addStretch(1)
        row.addWidget(ok_btn)
        self.body_layout.addLayout(row)

    def _on_retake(self) -> None:
        self.retake_requested = True
        self.accept()


class DiaryEntryDialog(FadeGlassDialog):
    """Диалог создания, чтения и редактирования записи дневника."""

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        interests: list[dict[str, Any]],
        entry: dict[str, Any] | None = None,
        prefill_title: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=520, parent=parent)
        self._i18n = i18n
        self._interests = interests
        self.delete_requested = False

        header = i18n.t("dlg_diary_edit_title") if entry else i18n.t("dlg_diary_new_title")
        h_lbl = QLabel(header, self._card)
        h_lbl.setStyleSheet(f"font-size: 19px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(h_lbl)

        self.body_layout.addWidget(self._lbl(i18n.t("dlg_diary_title_lbl")))
        self.title_input = QLineEdit(self._card)
        self.title_input.setPlaceholderText(i18n.t("dlg_diary_title_ph"))
        if entry:
            self.title_input.setText(str(entry.get("title", "")))
        elif prefill_title:
            self.title_input.setText(prefill_title)
        self.body_layout.addWidget(self.title_input)

        row_meta = QHBoxLayout()
        row_meta.setSpacing(10)

        c1 = QVBoxLayout()
        c1.addWidget(self._lbl(i18n.t("dlg_diary_date_lbl")))
        self.date_edit = QDateEdit(self._card)
        self.date_edit.setCalendarPopup(True)
        d = entry.get("entry_date") if entry else dt.date.today()
        if isinstance(d, dt.date):
            self.date_edit.setDate(QDate(d.year, d.month, d.day))
        else:
            self.date_edit.setDate(QDate.currentDate())
        c1.addWidget(self.date_edit)

        c2 = QVBoxLayout()
        c2.addWidget(self._lbl(i18n.t("dlg_diary_mood_lbl")))
        self.mood_combo = QComboBox(self._card)
        for mk in ["inspiration", "anticipation", "calm", "curiosity", "reflection"]:
            self.mood_combo.addItem(i18n.t(f"mood_{mk}"), mk)
        if entry:
            idx = self.mood_combo.findData(entry.get("mood_key", "inspiration"))
            if idx >= 0:
                self.mood_combo.setCurrentIndex(idx)
        c2.addWidget(self.mood_combo)

        c3 = QVBoxLayout()
        c3.addWidget(self._lbl(i18n.t("dlg_diary_interest_lbl")))
        self.interest_combo = QComboBox(self._card)
        for item in interests:
            label = item["title_kk"] if i18n.lang == "kk" else item["title_ru"]
            self.interest_combo.addItem(label, item)
        if entry:
            target_slug = entry.get("interest_slug")
            for i in range(self.interest_combo.count()):
                if self.interest_combo.itemData(i).get("slug") == target_slug:
                    self.interest_combo.setCurrentIndex(i)
                    break
        c3.addWidget(self.interest_combo)

        row_meta.addLayout(c1, 1)
        row_meta.addLayout(c2, 1)
        row_meta.addLayout(c3, 1)
        self.body_layout.addLayout(row_meta)

        self.body_layout.addWidget(self._lbl(i18n.t("dlg_diary_body_lbl")))
        self.content_edit = QTextEdit(self._card)
        self.content_edit.setPlaceholderText(i18n.t("dlg_diary_body_ph"))
        self.content_edit.setMinimumHeight(130)
        if entry:
            self.content_edit.setPlainText(str(entry.get("content", "")))
        self.body_layout.addWidget(self.content_edit)

        self.err_lbl = QLabel("", self._card)
        self.err_lbl.setStyleSheet(f"color: {palette.danger}; font-size: 12px;")
        self.err_lbl.hide()
        self.body_layout.addWidget(self.err_lbl)

        btns = QHBoxLayout()
        if entry:
            del_btn = QPushButton(i18n.t("delete"), self._card)
            del_btn.setObjectName("DangerButton")
            del_btn.clicked.connect(self._on_delete)
            btns.addWidget(del_btn)
        btns.addStretch(1)
        cancel_btn = QPushButton(i18n.t("cancel"), self._card)
        cancel_btn.setObjectName("GlassButton")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(i18n.t("save"), self._card)
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        self.body_layout.addLayout(btns)

    def _lbl(self, text: str) -> QLabel:
        l = QLabel(text, self._card)
        l.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {self._palette.text_secondary};")
        return l

    def _on_delete(self) -> None:
        self.delete_requested = True
        self.accept()

    def _on_save(self) -> None:
        if not self.title_input.text().strip() or not self.content_edit.toPlainText().strip():
            self.err_lbl.setText(self._i18n.t("dlg_diary_body_ph"))
            self.err_lbl.show()
            return
        self.accept()

    def values(self) -> dict[str, Any]:
        qd = self.date_edit.date()
        chosen_interest = self.interest_combo.currentData() or {}
        return {
            "entry_date": dt.date(qd.year(), qd.month(), qd.day()),
            "title": self.title_input.text().strip(),
            "content": self.content_edit.toPlainText().strip(),
            "mood_key": str(self.mood_combo.currentData()),
            "interest_slug": chosen_interest.get("slug", "learning"),
            "tag_ru": chosen_interest.get("title_ru", "Развитие"),
            "tag_kk": chosen_interest.get("title_kk", "Даму"),
        }


class EditProfileDialog(FadeGlassDialog):
    """Диалог редактирования профиля и цели исследования."""

    def __init__(
        self,
        user: dict[str, Any],
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=480, parent=parent)
        self._i18n = i18n
        lang = i18n.lang

        t_lbl = QLabel(i18n.t("dlg_edit_profile_title"), self._card)
        t_lbl.setStyleSheet(f"font-size: 19px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(t_lbl)

        self.body_layout.addWidget(self._lbl(i18n.t("dlg_profile_name")))
        self.name_input = QLineEdit(str(user.get("name", "")), self._card)
        self.body_layout.addWidget(self.name_input)

        self.body_layout.addWidget(self._lbl(i18n.t("dlg_profile_role")))
        role_val = user.get("role_badge_kk") if lang == "kk" else user.get("role_badge_ru")
        self.role_input = QLineEdit(str(role_val or ""), self._card)
        self.body_layout.addWidget(self.role_input)

        self.body_layout.addWidget(self._lbl(i18n.t("dlg_profile_bio")))
        self.bio_input = QTextEdit(self._card)
        self.bio_input.setPlainText(str(user.get("bio", "")))
        self.bio_input.setFixedHeight(74)
        self.body_layout.addWidget(self.bio_input)

        self.body_layout.addWidget(self._lbl(i18n.t("dlg_profile_goal")))
        self.goal_input = QLineEdit(str(user.get("research_goal", "")), self._card)
        self.body_layout.addWidget(self.goal_input)

        self.body_layout.addWidget(self._lbl(i18n.t("dlg_profile_pace")))
        self.pace_spin = QSpinBox(self._card)
        self.pace_spin.setRange(5, 120)
        self.pace_spin.setSingleStep(5)
        self.pace_spin.setValue(int(user.get("daily_pace_minutes", 15)))
        self.body_layout.addWidget(self.pace_spin)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c_btn = QPushButton(i18n.t("cancel"), self._card)
        c_btn.setObjectName("GlassButton")
        c_btn.clicked.connect(self.reject)
        s_btn = QPushButton(i18n.t("save"), self._card)
        s_btn.setObjectName("PrimaryButton")
        s_btn.clicked.connect(self._on_save)
        btns.addWidget(c_btn)
        btns.addWidget(s_btn)
        self.body_layout.addLayout(btns)

    def _lbl(self, text: str) -> QLabel:
        l = QLabel(text, self._card)
        l.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {self._palette.text_secondary};")
        return l

    def _on_save(self) -> None:
        if not self.name_input.text().strip():
            return
        self.accept()

    def values(self) -> dict[str, Any]:
        return {
            "name": self.name_input.text().strip(),
            "role_badge": self.role_input.text().strip(),
            "bio": self.bio_input.toPlainText().strip(),
            "research_goal": self.goal_input.text().strip(),
            "daily_pace_minutes": self.pace_spin.value(),
        }


class SupportDialog(FadeGlassDialog):
    """Диалог отправки обращения в поддержку."""

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=460, parent=parent)
        t_lbl = QLabel(i18n.t("dlg_support_title"), self._card)
        t_lbl.setStyleSheet(f"font-size: 19px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(t_lbl)

        s_lbl = QLabel(i18n.t("dlg_support_subject"), self._card)
        s_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_secondary};")
        self.body_layout.addWidget(s_lbl)
        self.subject_input = QLineEdit(self._card)
        self.subject_input.setPlaceholderText(i18n.t("dlg_support_subject_ph"))
        self.body_layout.addWidget(self.subject_input)

        m_lbl = QLabel(i18n.t("dlg_support_msg"), self._card)
        m_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_secondary};")
        self.body_layout.addWidget(m_lbl)
        self.msg_input = QTextEdit(self._card)
        self.msg_input.setPlaceholderText(i18n.t("dlg_support_msg_ph"))
        self.msg_input.setMinimumHeight(110)
        self.body_layout.addWidget(self.msg_input)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c_btn = QPushButton(i18n.t("cancel"), self._card)
        c_btn.setObjectName("GlassButton")
        c_btn.clicked.connect(self.reject)
        send_btn = QPushButton(i18n.t("dlg_support_send"), self._card)
        send_btn.setObjectName("PrimaryButton")
        send_btn.clicked.connect(self._on_send)
        btns.addWidget(c_btn)
        btns.addWidget(send_btn)
        self.body_layout.addLayout(btns)

    def _on_send(self) -> None:
        if not self.subject_input.text().strip() or not self.msg_input.toPlainText().strip():
            return
        self.accept()

    def values(self) -> dict[str, str]:
        return {
            "subject": self.subject_input.text().strip(),
            "message": self.msg_input.toPlainText().strip(),
        }


class ExperimentReflectionDialog(FadeGlassDialog):
    """Необязательная короткая заметка после завершения задания или шага недели."""

    def __init__(
        self,
        task_title: str,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=480, parent=parent)
        self._want_more: bool | None = None
        t = i18n.t

        badge = PillBadge(t("dlg_reflect_badge"), palette, tone="mint", parent=self._card)
        self.body_layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)

        title_lbl = QLabel(t("dlg_reflect_title"), self._card)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet(f"font-size: 19px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(title_lbl)

        if task_title:
            sub_lbl = QLabel(task_title, self._card)
            sub_lbl.setWordWrap(True)
            sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.accent}; font-weight: 600;")
            self.body_layout.addWidget(sub_lbl)

        q1_lbl = QLabel(t("dlg_reflect_liked_lbl"), self._card)
        q1_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
        self.body_layout.addWidget(q1_lbl)

        self.liked_edit = QTextEdit(self._card)
        self.liked_edit.setPlaceholderText(t("dlg_reflect_liked_ph"))
        self.liked_edit.setFixedHeight(88)
        self.body_layout.addWidget(self.liked_edit)

        q2_lbl = QLabel(t("dlg_reflect_more_lbl"), self._card)
        q2_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_secondary};")
        self.body_layout.addWidget(q2_lbl)

        more_row = QHBoxLayout()
        more_row.setSpacing(10)
        self._yes_btn = QPushButton(t("dlg_reflect_more_yes"), self._card)
        self._no_btn = QPushButton(t("dlg_reflect_more_no"), self._card)
        for btn in (self._yes_btn, self._no_btn):
            btn.setObjectName("FilterPill")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("active", False)
        self._yes_btn.clicked.connect(lambda: self._set_want_more(True))
        self._no_btn.clicked.connect(lambda: self._set_want_more(False))
        more_row.addWidget(self._yes_btn)
        more_row.addWidget(self._no_btn)
        more_row.addStretch(1)
        self.body_layout.addLayout(more_row)

        btns = QHBoxLayout()
        btns.addStretch(1)
        skip_btn = QPushButton(t("dlg_reflect_skip"), self._card)
        skip_btn.setObjectName("GlassButton")
        skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        skip_btn.clicked.connect(self.reject)

        save_btn = QPushButton(t("dlg_reflect_save"), self._card)
        save_btn.setObjectName("PrimaryButton")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self.accept)

        btns.addWidget(skip_btn)
        btns.addWidget(save_btn)
        self.body_layout.addLayout(btns)

    def _set_want_more(self, val: bool) -> None:
        self._want_more = None if self._want_more is val else val
        self._yes_btn.setProperty("active", self._want_more is True)
        self._no_btn.setProperty("active", self._want_more is False)
        for b in (self._yes_btn, self._no_btn):
            b.style().unpolish(b)
            b.style().polish(b)

    def values(self) -> dict[str, Any]:
        return {
            "liked_text": self.liked_edit.toPlainText().strip(),
            "want_more": self._want_more,
        }


class OnboardingDialog(FadeGlassDialog):
    """Лёгкое первое знакомство: цель, 1–3 интереса и первый маленький шаг."""

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, width=610, parent=parent)
        self._i18n = i18n
        self._lang = i18n.lang
        self._goal_key = ONBOARDING_GOALS[0]["key"]
        self._selected_slugs: list[str] = ["languages"]
        self.skipped = False
        t = i18n.t

        badge = PillBadge(t("onb_badge"), palette, tone="lavender", parent=self._card)
        self.body_layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)

        title = QLabel(t("onb_title"), self._card)
        title.setWordWrap(True)
        title.setStyleSheet(f"font-size: 21px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(title)

        # Вопрос 1: Цель
        goal_q = QLabel(t("onb_goal_q"), self._card)
        goal_q.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
        self.body_layout.addWidget(goal_q)

        goal_grid = QGridLayout()
        goal_grid.setHorizontalSpacing(10)
        goal_grid.setVerticalSpacing(8)
        self._goal_btns: dict[str, QPushButton] = {}
        for idx, g in enumerate(ONBOARDING_GOALS):
            g_title = g["title_kk"] if self._lang == "kk" else g["title_ru"]
            g_desc = g["desc_kk"] if self._lang == "kk" else g["desc_ru"]
            btn = QPushButton(f"{g_title}\n{g_desc}", self._card)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=g["key"]: self._select_goal(k))
            self._goal_btns[g["key"]] = btn
            r, c = divmod(idx, 2)
            goal_grid.addWidget(btn, r, c)
        self.body_layout.addLayout(goal_grid)

        # Вопрос 2: 1–3 интереса
        int_hdr = QHBoxLayout()
        int_q = QLabel(t("onb_interests_q"), self._card)
        int_q.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
        self._int_hint = QLabel("", self._card)
        self._int_hint.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        int_hdr.addWidget(int_q)
        int_hdr.addStretch(1)
        int_hdr.addWidget(self._int_hint)
        self.body_layout.addLayout(int_hdr)

        int_grid = QGridLayout()
        int_grid.setHorizontalSpacing(8)
        int_grid.setVerticalSpacing(8)
        self._int_btns: dict[str, QPushButton] = {}
        for idx, item in enumerate(ONBOARDING_INTERESTS):
            lbl = item["title_kk"] if self._lang == "kk" else item["title_ru"]
            btn = QPushButton(lbl, self._card)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, s=item["slug"]: self._toggle_interest(s))
            self._int_btns[item["slug"]] = btn
            r, c = divmod(idx, 3)
            int_grid.addWidget(btn, r, c)
        self.body_layout.addLayout(int_grid)

        # Предпросмотр первого маленького шага
        step_card = GlassCard(palette, variant="mint", radius=16, hoverable=False, with_shadow=False, parent=self._card)
        sl = QVBoxLayout(step_card)
        sl.setContentsMargins(16, 12, 16, 12)
        sl.setSpacing(4)
        step_lbl = QLabel(t("onb_first_step_lbl"), step_card)
        step_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {palette.accent};")
        self._step_preview = QLabel("", step_card)
        self._step_preview.setWordWrap(True)
        self._step_preview.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
        sl.addWidget(step_lbl)
        sl.addWidget(self._step_preview)
        self.body_layout.addWidget(step_card)

        # Кнопки: Пропустить или Начать
        btns = QHBoxLayout()
        skip_btn = QPushButton(t("onb_skip"), self._card)
        skip_btn.setObjectName("LinkButton")
        skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        skip_btn.clicked.connect(self._on_skip)

        start_btn = QPushButton(f"{t('onb_start')}  →", self._card)
        start_btn.setObjectName("PrimaryButton")
        start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        start_btn.clicked.connect(self._on_start)

        btns.addWidget(skip_btn)
        btns.addStretch(1)
        btns.addWidget(start_btn)
        self.body_layout.addLayout(btns)

        self._refresh_selection()

    def _btn_style(self, selected: bool, multiline: bool = False) -> str:
        p = self._palette
        bg = p.accent_soft if selected else ("rgba(255,255,255,16)" if p.is_dark else "rgba(255,255,255,205)")
        border = p.accent if selected else p.input_border
        pad = "10px 12px" if multiline else "9px 12px"
        return f"""
            QPushButton {{
                background: {bg};
                border: 1.5px solid {border};
                border-radius: 14px;
                padding: {pad};
                font-size: 12px;
                font-weight: {"600" if selected else "500"};
                color: {p.text_primary};
                text-align: {"left" if multiline else "center"};
            }}
            QPushButton:hover {{
                border-color: {p.accent};
            }}
        """

    def _select_goal(self, key: str) -> None:
        self._goal_key = key
        self._refresh_selection()

    def _toggle_interest(self, slug: str) -> None:
        if slug in self._selected_slugs:
            if len(self._selected_slugs) > 1:
                self._selected_slugs.remove(slug)
        else:
            if len(self._selected_slugs) >= 3:
                self._selected_slugs.pop(0)
            self._selected_slugs.append(slug)
        self._refresh_selection()

    def _refresh_selection(self) -> None:
        for k, btn in self._goal_btns.items():
            btn.setStyleSheet(self._btn_style(k == self._goal_key, multiline=True))
        for slug, btn in self._int_btns.items():
            is_on = slug in self._selected_slugs
            base = next(
                (it["title_kk"] if self._lang == "kk" else it["title_ru"] for it in ONBOARDING_INTERESTS if it["slug"] == slug),
                slug,
            )
            btn.setText(f"{'✓ ' if is_on else ''}{base}")
            btn.setStyleSheet(self._btn_style(is_on, multiline=False))

        self._int_hint.setText(self._i18n.t("onb_interests_hint", count=len(self._selected_slugs)))
        first_slug = self._selected_slugs[0] if self._selected_slugs else "languages"
        step = get_interest_next_step({"slug": first_slug, "progress_current": 1})
        step_title = step["next_step_kk"] if self._lang == "kk" else step["next_step_ru"]
        self._step_preview.setText(f"{step_title} ({step['duration_minutes']} min)")

    def _on_skip(self) -> None:
        self.skipped = True
        self.accept()

    def _on_start(self) -> None:
        self.skipped = False
        self.accept()

    def values(self) -> dict[str, Any]:
        return {
            "goal_key": self._goal_key,
            "selected_slugs": list(self._selected_slugs),
            "skipped": self.skipped,
        }
