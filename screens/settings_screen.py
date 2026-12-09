"""Экран «Настройки» (Предпочтения, Аккаунт и безопасность, Данные и приватность)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTime, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from auth import validate_password_strength
from config import is_dev_mode
from i18n import TIMEZONES, I18nManager
from theme import ThemePalette
from widgets.glass_card import GlassCard
from widgets.toggle import GlassToggle, SegmentedControl


class SettingsScreen(QWidget):
    """Экран настроек с тремя вкладками, живым переключением языка и темы."""

    saveSettingsRequested = Signal(dict)
    changePasswordRequested = Signal(str, str)
    exportDataRequested = Signal()
    resetProgressRequested = Signal()
    seedDemoRequested = Signal()
    clearDemoRequested = Signal()

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._palette = palette
        self._user: dict[str, Any] = {}
        self._active_tab = "prefs"
        self._dirty = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        self._body = QWidget()
        scroll.setWidget(self._body)
        main = QVBoxLayout(self._body)
        main.setContentsMargins(6, 6, 12, 18)
        main.setSpacing(16)

        # Заголовок
        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t_col.setSpacing(4)
        self._title_lbl = QLabel(self._body)
        self._sub_lbl = QLabel(self._body)
        t_col.addWidget(self._title_lbl)
        t_col.addWidget(self._sub_lbl)
        hdr.addLayout(t_col, 1)
        self._right_badge = QLabel(self._body)
        hdr.addWidget(self._right_badge, alignment=Qt.AlignmentFlag.AlignTop)
        main.addLayout(hdr)

        # Вкладки
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(8)
        self._tab_btns: dict[str, QPushButton] = {}
        for tk in ("prefs", "account", "privacy"):
            btn = QPushButton(self._body)
            btn.setObjectName("FilterPill")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("active", tk == self._active_tab)
            btn.clicked.connect(lambda _c=False, k=tk: self._switch_tab(k))
            self._tab_btns[tk] = btn
            tabs_row.addWidget(btn)
        tabs_row.addStretch(1)
        main.addLayout(tabs_row)

        self._stack = QStackedWidget(self._body)
        main.addWidget(self._stack)

        # === Вкладка 1: Предпочтения ===
        prefs_page = QWidget()
        prefs_cols = QHBoxLayout(prefs_page)
        prefs_cols.setContentsMargins(0, 0, 0, 0)
        prefs_cols.setSpacing(16)

        left_col = QVBoxLayout()
        left_col.setSpacing(14)

        # Регион и время
        self._region_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=prefs_page)
        rg_l = QVBoxLayout(self._region_card)
        rg_l.setContentsMargins(22, 18, 22, 18)
        rg_l.setSpacing(12)
        self._region_title = QLabel(self._region_card)
        rg_l.addWidget(self._region_title)

        rg_row = QHBoxLayout()
        rg_row.setSpacing(14)
        l_col = QVBoxLayout()
        l_col.setSpacing(4)
        self._lang_lbl = QLabel(self._region_card)
        self._lang_combo = QComboBox(self._region_card)
        self._lang_combo.addItem("Русский", "ru")
        self._lang_combo.addItem("Қазақша", "kk")
        self._lang_combo.currentIndexChanged.connect(self._mark_dirty)
        l_col.addWidget(self._lang_lbl)
        l_col.addWidget(self._lang_combo)

        tz_col = QVBoxLayout()
        tz_col.setSpacing(4)
        self._tz_lbl = QLabel(self._region_card)
        self._tz_combo = QComboBox(self._region_card)
        for tz in TIMEZONES:
            self._tz_combo.addItem(tz, tz)
        self._tz_combo.currentIndexChanged.connect(self._mark_dirty)
        tz_col.addWidget(self._tz_lbl)
        tz_col.addWidget(self._tz_combo)

        rg_row.addLayout(l_col, 1)
        rg_row.addLayout(tz_col, 1)
        rg_l.addLayout(rg_row)
        self._region_hint = QLabel(self._region_card)
        rg_l.addWidget(self._region_hint)
        left_col.addWidget(self._region_card)

        # Уведомления и напоминания (по умолчанию выключены до явного включения)
        self._notif_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=prefs_page)
        nf_l = QVBoxLayout(self._notif_card)
        nf_l.setContentsMargins(22, 18, 22, 18)
        nf_l.setSpacing(12)
        self._notif_title = QLabel(self._notif_card)
        nf_l.addWidget(self._notif_title)

        # Главный тумблер напоминаний + выбор времени
        master_row = QHBoxLayout()
        master_tc = QVBoxLayout()
        master_tc.setSpacing(2)
        self._rem_master_lbl = QLabel(self._notif_card)
        self._rem_master_sub = QLabel(self._notif_card)
        master_tc.addWidget(self._rem_master_lbl)
        master_tc.addWidget(self._rem_master_sub)
        self._t_reminders = GlassToggle(palette, False, self._notif_card)
        self._t_reminders.toggled.connect(self._on_reminders_toggled)
        master_row.addLayout(master_tc, 1)
        master_row.addWidget(self._t_reminders)
        nf_l.addLayout(master_row)

        time_row = QHBoxLayout()
        self._rem_time_lbl = QLabel(self._notif_card)
        self._notify_time_edit = QTimeEdit(self._notif_card)
        self._notify_time_edit.setDisplayFormat("HH:mm")
        self._notify_time_edit.setTime(QTime(20, 0))
        self._notify_time_edit.setFixedWidth(110)
        self._notify_time_edit.timeChanged.connect(lambda _t: self._mark_dirty())
        time_row.addWidget(self._rem_time_lbl, 1)
        time_row.addWidget(self._notify_time_edit)
        nf_l.addLayout(time_row)

        self._t_daily = GlassToggle(palette, False, self._notif_card)
        self._t_diary = GlassToggle(palette, False, self._notif_card)
        self._t_news = GlassToggle(palette, False, self._notif_card)
        for tg in (self._t_daily, self._t_diary, self._t_news):
            tg.toggled.connect(lambda _v: self._mark_dirty())

        self._nf_rows: list[tuple[QLabel, QLabel]] = []
        for tg in (self._t_daily, self._t_diary, self._t_news):
            r = QHBoxLayout()
            tc = QVBoxLayout()
            tc.setSpacing(2)
            t1 = QLabel(self._notif_card)
            t2 = QLabel(self._notif_card)
            tc.addWidget(t1)
            tc.addWidget(t2)
            r.addLayout(tc, 1)
            r.addWidget(tg)
            nf_l.addLayout(r)
            self._nf_rows.append((t1, t2))
        left_col.addWidget(self._notif_card)

        # Оформление и уменьшение анимаций
        self._theme_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=prefs_page)
        th_outer = QVBoxLayout(self._theme_card)
        th_outer.setContentsMargins(22, 18, 22, 18)
        th_outer.setSpacing(14)

        th_l = QHBoxLayout()
        th_l.setSpacing(14)
        th_txt = QVBoxLayout()
        th_txt.setSpacing(4)
        self._theme_title = QLabel(self._theme_card)
        self._theme_sub = QLabel(self._theme_card)
        th_txt.addWidget(self._theme_title)
        th_txt.addWidget(self._theme_sub)
        self._theme_seg = SegmentedControl(
            palette,
            [("light", "Светлая"), ("dark", "Тёмная"), ("system", "Системная")],
            selected_key="light",
            parent=self._theme_card,
        )
        self._theme_seg.setFixedWidth(280)
        self._theme_seg.selectionChanged.connect(lambda _k: self._mark_dirty())
        th_l.addLayout(th_txt, 1)
        th_l.addWidget(self._theme_seg)
        th_outer.addLayout(th_l)

        anim_row = QHBoxLayout()
        anim_tc = QVBoxLayout()
        anim_tc.setSpacing(2)
        self._reduce_anim_title = QLabel(self._theme_card)
        self._reduce_anim_sub = QLabel(self._theme_card)
        anim_tc.addWidget(self._reduce_anim_title)
        anim_tc.addWidget(self._reduce_anim_sub)
        self._t_reduce_anim = GlassToggle(palette, False, self._theme_card)
        self._t_reduce_anim.toggled.connect(lambda _v: self._mark_dirty())
        anim_row.addLayout(anim_tc, 1)
        anim_row.addWidget(self._t_reduce_anim)
        th_outer.addLayout(anim_row)

        left_col.addWidget(self._theme_card)
        left_col.addStretch(1)

        # Правая колонка: AI-ментор + Личное остаётся личным + Безопасность
        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        self._mentor_card = GlassCard(palette, variant="lavender", radius=22, hoverable=False, parent=prefs_page)
        mn_l = QVBoxLayout(self._mentor_card)
        mn_l.setContentsMargins(22, 18, 22, 18)
        mn_l.setSpacing(12)
        self._mentor_title = QLabel(self._mentor_card)
        self._mentor_desc = QLabel(self._mentor_card)
        self._mentor_desc.setWordWrap(True)
        self._mentor_style_lbl = QLabel(self._mentor_card)
        self._mentor_seg = SegmentedControl(
            palette,
            [("soft", "Мягкий"), ("direct", "Прямой"), ("flexible", "Гибкий")],
            selected_key="soft",
            parent=self._mentor_card,
        )
        self._mentor_seg.selectionChanged.connect(lambda _k: self._mark_dirty())

        obs_row = QHBoxLayout()
        obs_tc = QVBoxLayout()
        obs_tc.setSpacing(2)
        self._obs_title = QLabel(self._mentor_card)
        self._obs_sub = QLabel(self._mentor_card)
        obs_tc.addWidget(self._obs_title)
        obs_tc.addWidget(self._obs_sub)
        self._t_obs = GlassToggle(palette, True, self._mentor_card)
        self._t_obs.toggled.connect(lambda _v: self._mark_dirty())
        obs_row.addLayout(obs_tc, 1)
        obs_row.addWidget(self._t_obs)

        mn_l.addWidget(self._mentor_title)
        mn_l.addWidget(self._mentor_desc)
        mn_l.addWidget(self._mentor_style_lbl)
        mn_l.addWidget(self._mentor_seg)
        mn_l.addLayout(obs_row)
        right_col.addWidget(self._mentor_card)

        self._priv_short_card = GlassCard(palette, variant="default", radius=20, hoverable=False, parent=prefs_page)
        ps_l = QVBoxLayout(self._priv_short_card)
        ps_l.setContentsMargins(20, 16, 20, 16)
        ps_l.setSpacing(8)
        self._priv_short_title = QLabel(self._priv_short_card)
        self._priv_short_desc = QLabel(self._priv_short_card)
        self._priv_short_desc.setWordWrap(True)
        self._priv_short_btn = QPushButton(self._priv_short_card)
        self._priv_short_btn.setObjectName("LinkButton")
        self._priv_short_btn.clicked.connect(lambda: self._switch_tab("privacy"))
        ps_l.addWidget(self._priv_short_title)
        ps_l.addWidget(self._priv_short_desc)
        ps_l.addWidget(self._priv_short_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        right_col.addWidget(self._priv_short_card)

        self._sec_short_card = GlassCard(palette, variant="default", radius=20, hoverable=False, parent=prefs_page)
        ss_l = QHBoxLayout(self._sec_short_card)
        ss_l.setContentsMargins(20, 16, 20, 16)
        ss_tc = QVBoxLayout()
        ss_tc.setSpacing(4)
        self._sec_short_title = QLabel(self._sec_short_card)
        self._sec_short_desc = QLabel(self._sec_short_card)
        ss_tc.addWidget(self._sec_short_title)
        ss_tc.addWidget(self._sec_short_desc)
        self._sec_short_btn = QPushButton(self._sec_short_card)
        self._sec_short_btn.setObjectName("LinkButton")
        self._sec_short_btn.clicked.connect(lambda: self._switch_tab("account"))
        ss_l.addLayout(ss_tc, 1)
        ss_l.addWidget(self._sec_short_btn)
        right_col.addWidget(self._sec_short_card)
        right_col.addStretch(1)

        prefs_cols.addLayout(left_col, 62)
        prefs_cols.addLayout(right_col, 38)
        self._stack.addWidget(prefs_page)

        # === Вкладка 2: Аккаунт и безопасность ===
        acct_page = QWidget()
        ac_l = QVBoxLayout(acct_page)
        ac_l.setContentsMargins(0, 0, 0, 0)
        ac_l.setSpacing(14)

        self._pw_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=acct_page)
        pw_l = QVBoxLayout(self._pw_card)
        pw_l.setContentsMargins(24, 20, 24, 20)
        pw_l.setSpacing(10)
        self._pw_card_title = QLabel(self._pw_card)
        self._old_pw_lbl = QLabel(self._pw_card)
        self._old_pw_in = QLineEdit(self._pw_card)
        self._old_pw_in.setEchoMode(QLineEdit.EchoMode.Password)
        self._new_pw_lbl = QLabel(self._pw_card)
        self._new_pw_in = QLineEdit(self._pw_card)
        self._new_pw_in.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw_status = QLabel("", self._pw_card)
        self._pw_status.hide()
        self._pw_save_btn = QPushButton(self._pw_card)
        self._pw_save_btn.setObjectName("PrimaryButton")
        self._pw_save_btn.clicked.connect(self._on_change_password)
        pw_l.addWidget(self._pw_card_title)
        pw_l.addWidget(self._old_pw_lbl)
        pw_l.addWidget(self._old_pw_in)
        pw_l.addWidget(self._new_pw_lbl)
        pw_l.addWidget(self._new_pw_in)
        pw_l.addWidget(self._pw_status)
        pw_l.addWidget(self._pw_save_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        ac_l.addWidget(self._pw_card)

        self._sess_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=acct_page)
        se_l = QHBoxLayout(self._sess_card)
        se_l.setContentsMargins(24, 18, 24, 18)
        se_tc = QVBoxLayout()
        self._sess_title = QLabel(self._sess_card)
        self._sess_desc = QLabel(self._sess_card)
        se_tc.addWidget(self._sess_title)
        se_tc.addWidget(self._sess_desc)
        self._t_remember = GlassToggle(palette, True, self._sess_card)
        self._t_remember.toggled.connect(lambda _v: self._mark_dirty())
        se_l.addLayout(se_tc, 1)
        se_l.addWidget(self._t_remember)
        ac_l.addWidget(self._sess_card)
        ac_l.addStretch(1)
        self._stack.addWidget(acct_page)

        # === Вкладка 3: Данные и приватность ===
        priv_page = QWidget()
        pr_l = QVBoxLayout(priv_page)
        pr_l.setContentsMargins(0, 0, 0, 0)
        pr_l.setSpacing(14)

        self._export_card = GlassCard(palette, variant="mint", radius=22, hoverable=False, parent=priv_page)
        ex_l = QVBoxLayout(self._export_card)
        ex_l.setContentsMargins(24, 20, 24, 20)
        ex_l.setSpacing(10)
        self._export_title = QLabel(self._export_card)
        self._export_desc = QLabel(self._export_card)
        self._export_desc.setWordWrap(True)
        self._export_btn = QPushButton(self._export_card)
        self._export_btn.setObjectName("PrimaryButton")
        self._export_btn.clicked.connect(self.exportDataRequested.emit)
        ex_l.addWidget(self._export_title)
        ex_l.addWidget(self._export_desc)
        ex_l.addWidget(self._export_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        pr_l.addWidget(self._export_card)

        self._reset_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=priv_page)
        rs_l = QVBoxLayout(self._reset_card)
        rs_l.setContentsMargins(24, 20, 24, 20)
        rs_l.setSpacing(10)
        self._reset_title = QLabel(self._reset_card)
        self._reset_desc = QLabel(self._reset_card)
        self._reset_desc.setWordWrap(True)
        self._reset_btn = QPushButton(self._reset_card)
        self._reset_btn.setObjectName("DangerButton")
        self._reset_btn.clicked.connect(self.resetProgressRequested.emit)
        rs_l.addWidget(self._reset_title)
        rs_l.addWidget(self._reset_desc)
        rs_l.addWidget(self._reset_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        pr_l.addWidget(self._reset_card)

        # Dev-инструменты: демо-данные журнала активности (скрыты в production)
        self._dev_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=priv_page)
        dv_l = QVBoxLayout(self._dev_card)
        dv_l.setContentsMargins(24, 20, 24, 20)
        dv_l.setSpacing(10)
        self._dev_title = QLabel(self._dev_card)
        self._dev_desc = QLabel(self._dev_card)
        self._dev_desc.setWordWrap(True)
        self._dev_buttons = QHBoxLayout()
        self._dev_buttons.setSpacing(10)
        self._dev_seed_btn = QPushButton(self._dev_card)
        self._dev_seed_btn.setObjectName("PrimaryButton")
        self._dev_seed_btn.clicked.connect(self.seedDemoRequested.emit)
        self._dev_clear_btn = QPushButton(self._dev_card)
        self._dev_clear_btn.setObjectName("GlassButton")
        self._dev_clear_btn.clicked.connect(self.clearDemoRequested.emit)
        dv_l.addWidget(self._dev_title)
        dv_l.addWidget(self._dev_desc)
        self._dev_buttons.addWidget(self._dev_seed_btn)
        self._dev_buttons.addWidget(self._dev_clear_btn)
        self._dev_buttons.addStretch(1)
        dv_l.addLayout(self._dev_buttons)
        self._dev_card.setVisible(is_dev_mode())
        pr_l.addWidget(self._dev_card)
        pr_l.addStretch(1)
        self._stack.addWidget(priv_page)

        # Нижняя панель: статус несохранённых изменений + Отменить / Сохранить изменения
        bot_bar = QHBoxLayout()
        bot_bar.setSpacing(10)
        self._status_lbl = QLabel("", self._body)
        self._cancel_btn = QPushButton(self._body)
        self._cancel_btn.setObjectName("GlassButton")
        self._cancel_btn.clicked.connect(self._on_cancel)
        self._save_btn = QPushButton(self._body)
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.clicked.connect(self._on_save)
        self._ver_lbl = QLabel(self._body)

        bot_bar.addWidget(self._status_lbl)
        bot_bar.addStretch(1)
        bot_bar.addWidget(self._cancel_btn)
        bot_bar.addWidget(self._save_btn)
        bot_bar.addSpacing(12)
        bot_bar.addWidget(self._ver_lbl)
        main.addLayout(bot_bar)

        self.set_palette(palette)
        self.retranslate()

    def _switch_tab(self, tab_key: str) -> None:
        self._active_tab = tab_key
        idx_map = {"prefs": 0, "account": 1, "privacy": 2}
        self._stack.setCurrentIndex(idx_map.get(tab_key, 0))
        for k, btn in self._tab_btns.items():
            btn.setProperty("active", k == tab_key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _mark_dirty(self) -> None:
        self._dirty = True
        self._status_lbl.setText(self._i18n.t("settings_unsaved"))
        self._status_lbl.setStyleSheet(f"font-size: 12px; color: {self._palette.text_secondary};")

    def _on_reminders_toggled(self, enabled: bool) -> None:
        self._sync_reminders_enabled(enabled)
        self._mark_dirty()

    def _sync_reminders_enabled(self, enabled: bool) -> None:
        self._notify_time_edit.setEnabled(enabled)
        for tg in (self._t_daily, self._t_diary, self._t_news):
            tg.setEnabled(enabled)

    def set_data(self, user: dict[str, Any]) -> None:
        self._user = user
        self._load_user_values()

    def _load_user_values(self) -> None:
        if not self._user:
            return
        widgets_to_block = (
            self._lang_combo,
            self._tz_combo,
            self._t_reminders,
            self._notify_time_edit,
            self._t_daily,
            self._t_diary,
            self._t_news,
            self._t_reduce_anim,
            self._t_obs,
            self._t_remember,
        )
        for w in widgets_to_block:
            w.blockSignals(True)

        idx_l = self._lang_combo.findData(self._user.get("language", "ru"))
        self._lang_combo.setCurrentIndex(max(0, idx_l))
        idx_t = self._tz_combo.findData(self._user.get("timezone", TIMEZONES[0]))
        self._tz_combo.setCurrentIndex(max(0, idx_t))

        rem_on = bool(self._user.get("reminders_enabled", False))
        self._t_reminders.setChecked(rem_on)
        raw_time = str(self._user.get("notify_time", "20:00") or "20:00")
        parsed_t = QTime.fromString(raw_time, "HH:mm")
        if not parsed_t.isValid():
            parsed_t = QTime(20, 0)
        self._notify_time_edit.setTime(parsed_t)

        self._t_daily.setChecked(bool(self._user.get("notify_daily_task", False)))
        self._t_diary.setChecked(bool(self._user.get("notify_diary_time", False)))
        self._t_news.setChecked(bool(self._user.get("notify_news", False)))
        self._sync_reminders_enabled(rem_on)

        self._theme_seg.set_selected(str(self._user.get("theme_mode", "light")), emit=False)
        self._t_reduce_anim.setChecked(bool(self._user.get("reduce_animations", False)))
        self._mentor_seg.set_selected(str(self._user.get("mentor_style", "soft")), emit=False)
        self._t_obs.setChecked(bool(self._user.get("personal_insights", True)))
        self._t_remember.setChecked(bool(self._user.get("remember_session", True)))

        for w in widgets_to_block:
            w.blockSignals(False)

        self._dirty = False
        self._status_lbl.setText("")

    def _on_cancel(self) -> None:
        self._load_user_values()

    def _on_save(self) -> None:
        payload = {
            "language": str(self._lang_combo.currentData()),
            "timezone": str(self._tz_combo.currentData()),
            "theme_mode": self._theme_seg.selected(),
            "reduce_animations": self._t_reduce_anim.isChecked(),
            "mentor_style": self._mentor_seg.selected(),
            "personal_insights": self._t_obs.isChecked(),
            "reminders_enabled": self._t_reminders.isChecked(),
            "notify_time": self._notify_time_edit.time().toString("HH:mm"),
            "notify_daily_task": self._t_daily.isChecked(),
            "notify_diary_time": self._t_diary.isChecked(),
            "notify_news": self._t_news.isChecked(),
            "remember_session": self._t_remember.isChecked(),
        }
        self._dirty = False
        self._status_lbl.setText(f"✓  {self._i18n.t('settings_saved_msg')}")
        self._status_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {self._palette.accent};")
        self.saveSettingsRequested.emit(payload)

    def _on_change_password(self) -> None:
        old_pw = self._old_pw_in.text()
        new_pw = self._new_pw_in.text()
        err = validate_password_strength(new_pw)
        if err is not None:
            self._pw_status.setText(self._i18n.t(err))
            self._pw_status.setStyleSheet(f"font-size: 12px; color: {self._palette.danger};")
            self._pw_status.show()
            return
        self._pw_status.hide()
        self.changePasswordRequested.emit(old_pw, new_pw)

    def show_password_feedback(self, ok: bool) -> None:
        t = self._i18n.t
        if ok:
            self._old_pw_in.clear()
            self._new_pw_in.clear()
            self._pw_status.setText(t("settings_acct_pw_ok"))
            self._pw_status.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {self._palette.accent};")
        else:
            self._pw_status.setText(t("settings_acct_pw_bad"))
            self._pw_status.setStyleSheet(f"font-size: 12px; color: {self._palette.danger};")
        self._pw_status.show()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        for w in (
            self._region_card,
            self._notif_card,
            self._theme_card,
            self._theme_seg,
            self._mentor_card,
            self._mentor_seg,
            self._priv_short_card,
            self._sec_short_card,
            self._pw_card,
            self._sess_card,
            self._export_card,
            self._reset_card,
            self._dev_card,
            self._t_reminders,
            self._t_daily,
            self._t_diary,
            self._t_news,
            self._t_reduce_anim,
            self._t_obs,
            self._t_remember,
        ):
            w.set_palette(palette)

        self._title_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        self._sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._right_badge.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")
        for lbl in (
            self._region_title,
            self._notif_title,
            self._theme_title,
            self._mentor_title,
            self._priv_short_title,
            self._sec_short_title,
            self._pw_card_title,
            self._sess_title,
            self._export_title,
            self._reset_title,
            self._dev_title,
        ):
            lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")

        for lbl in (
            self._lang_lbl,
            self._tz_lbl,
            self._rem_time_lbl,
            self._mentor_style_lbl,
            self._old_pw_lbl,
            self._new_pw_lbl,
        ):
            lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.text_secondary};")

        for lbl in (
            self._region_hint,
            self._theme_sub,
            self._reduce_anim_sub,
            self._rem_master_sub,
            self._mentor_desc,
            self._obs_sub,
            self._priv_short_desc,
            self._sec_short_desc,
            self._sess_desc,
            self._export_desc,
            self._reset_desc,
            self._dev_desc,
            self._ver_lbl,
        ):
            lbl.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")

        self._obs_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
        self._rem_master_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
        self._reduce_anim_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
        for t1, t2 in self._nf_rows:
            t1.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
            t2.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")

    def retranslate(self) -> None:
        t = self._i18n.t
        self._title_lbl.setText(t("settings_title"))
        self._sub_lbl.setText(t("settings_subtitle"))
        self._right_badge.setText(f"{t('settings_badge')} ✦")
        self._tab_btns["prefs"].setText(t("settings_tab_prefs"))
        self._tab_btns["account"].setText(t("settings_tab_account"))
        self._tab_btns["privacy"].setText(t("settings_tab_privacy"))

        self._region_title.setText(t("settings_region_title"))
        self._lang_lbl.setText(t("settings_lang_label"))
        self._tz_lbl.setText(t("settings_tz_label"))
        self._region_hint.setText(t("settings_region_hint"))

        self._notif_title.setText(t("settings_notif_title"))
        self._rem_master_lbl.setText(t("settings_reminders_enable"))
        self._rem_master_sub.setText(t("settings_reminders_enable_sub"))
        self._rem_time_lbl.setText(t("settings_reminders_time"))
        nf_keys = [
            ("settings_notif_daily", "settings_notif_daily_sub"),
            ("settings_notif_diary", "settings_notif_diary_sub"),
            ("settings_notif_news", "settings_notif_news_sub"),
        ]
        for idx, (t1, t2) in enumerate(self._nf_rows):
            t1.setText(t(nf_keys[idx][0]))
            t2.setText(t(nf_keys[idx][1]))

        self._theme_title.setText(t("settings_theme_title"))
        self._theme_sub.setText(t("settings_theme_sub"))
        self._theme_seg.set_labels(
            [("light", t("theme_light")), ("dark", t("theme_dark")), ("system", t("theme_system"))]
        )
        self._reduce_anim_title.setText(t("settings_reduce_anim"))
        self._reduce_anim_sub.setText(t("settings_reduce_anim_sub"))

        self._mentor_title.setText(f"✦  {t('settings_mentor_title')}")
        self._mentor_desc.setText(t("settings_mentor_desc"))
        self._mentor_style_lbl.setText(t("settings_mentor_style"))
        self._mentor_seg.set_labels(
            [("soft", t("mentor_soft")), ("direct", t("mentor_direct")), ("flexible", t("mentor_flexible"))]
        )
        self._obs_title.setText(t("settings_personal_obs"))
        self._obs_sub.setText(t("settings_personal_obs_sub"))

        self._priv_short_title.setText(t("settings_privacy_card_title"))
        self._priv_short_desc.setText(t("settings_privacy_card_desc"))
        self._priv_short_btn.setText(f"{t('settings_manage_data')} ↗")
        self._sec_short_title.setText(t("settings_security_card_title"))
        self._sec_short_desc.setText(t("settings_security_card_desc"))
        self._sec_short_btn.setText(f"{t('settings_configure')} →")

        self._pw_card_title.setText(t("settings_acct_title"))
        self._old_pw_lbl.setText(t("settings_acct_old_pw"))
        self._new_pw_lbl.setText(t("settings_acct_new_pw"))
        self._pw_save_btn.setText(t("settings_acct_update_pw"))
        self._sess_title.setText(t("settings_acct_session_title"))
        self._sess_desc.setText(t("settings_acct_remember"))

        self._export_title.setText(t("settings_data_export_title"))
        self._export_desc.setText(t("settings_data_export_desc"))
        self._export_btn.setText(t("settings_data_export_btn"))
        self._reset_title.setText(t("settings_data_reset_title"))
        self._reset_desc.setText(t("settings_data_reset_desc"))
        self._reset_btn.setText(t("settings_data_reset_btn"))

        self._dev_title.setText(t("settings_dev_title"))
        self._dev_desc.setText(t("settings_dev_desc"))
        self._dev_seed_btn.setText(t("settings_dev_seed_btn"))
        self._dev_clear_btn.setText(t("settings_dev_clear_btn"))

        self._cancel_btn.setText(t("cancel"))
        self._save_btn.setText(t("save_changes"))
        self._ver_lbl.setText(t("version_label"))
        if self._dirty:
            self._status_lbl.setText(t("settings_unsaved"))
