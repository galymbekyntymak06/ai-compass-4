"""Экран «Дневник» (календарь месяца, лента записей, поиск, AI-наблюдения, вопрос дня)."""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from i18n import MONTH_NAMES, WEEKDAY_SHORT, I18nManager
from theme import ThemePalette
from widgets.glass_card import EmptyStateCard, GlassCard, PillBadge
from widgets.illustrations import SparkChartWidget
from widgets.progress_bar import CompassProgressBar


class MonthCalendarCard(GlassCard):
    """Интерактивный календарь месяца с отметками дней с записями."""

    dateSelected = Signal(object)  # dt.date | None

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, variant="default", radius=20, hoverable=False, parent=parent)
        self._i18n = i18n
        today = dt.date.today()
        self._year = today.year
        self._month = today.month
        self._marked_dates: set[dt.date] = set()
        self._selected_date: dt.date | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        hdr = QHBoxLayout()
        self._month_lbl = QLabel(self)
        self._prev_btn = QPushButton("‹", self)
        self._prev_btn.setFlat(True)
        self._prev_btn.setFixedSize(26, 26)
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.clicked.connect(self._prev_month)

        self._next_btn = QPushButton("›", self)
        self._next_btn.setFlat(True)
        self._next_btn.setFixedSize(26, 26)
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.clicked.connect(self._next_month)

        hdr.addWidget(self._month_lbl, 1)
        hdr.addWidget(self._prev_btn)
        hdr.addWidget(self._next_btn)
        layout.addLayout(hdr)

        self._grid = QGridLayout()
        self._grid.setHorizontalSpacing(4)
        self._grid.setVerticalSpacing(4)
        layout.addLayout(self._grid)

        bot = QHBoxLayout()
        self._legend_lbl = QLabel(self)
        self._clear_btn = QPushButton(self)
        self._clear_btn.setObjectName("LinkButton")
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.clicked.connect(lambda: self._select_date(None))
        self._clear_btn.hide()
        bot.addWidget(self._legend_lbl)
        bot.addStretch(1)
        bot.addWidget(self._clear_btn)
        layout.addLayout(bot)

        self.retranslate()

    def set_marked_dates(self, dates: set[dt.date]) -> None:
        self._marked_dates = dates
        self._rebuild_days()

    def current_year_month(self) -> tuple[int, int]:
        return self._year, self._month

    def _prev_month(self) -> None:
        if self._month == 1:
            self._month = 12
            self._year -= 1
        else:
            self._month -= 1
        self.retranslate()

    def _next_month(self) -> None:
        if self._month == 12:
            self._month = 1
            self._year += 1
        else:
            self._month += 1
        self.retranslate()

    def _select_date(self, date_val: dt.date | None) -> None:
        if date_val == self._selected_date:
            self._selected_date = None
        else:
            self._selected_date = date_val
        self._clear_btn.setVisible(self._selected_date is not None)
        self._rebuild_days()
        self.dateSelected.emit(self._selected_date)

    def set_palette(self, palette: ThemePalette) -> None:
        super().set_palette(palette)
        self._month_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
        self._legend_lbl.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        for b in (self._prev_btn, self._next_btn):
            b.setStyleSheet(f"color: {palette.text_secondary}; border: none; font-size: 16px;")
        self._rebuild_days()

    def retranslate(self) -> None:
        lang = self._i18n.lang
        months = MONTH_NAMES.get(lang, MONTH_NAMES["ru"])
        self._month_lbl.setText(f"{months[self._month - 1]} {self._year}")
        self._legend_lbl.setText(f"●  {self._i18n.t('diary_calendar_legend')}")
        self._clear_btn.setText(self._i18n.t("diary_clear_day"))
        self._rebuild_days()

    def _rebuild_days(self) -> None:
        while self._grid.count():
            it = self._grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        lang = self._i18n.lang
        weekdays = WEEKDAY_SHORT.get(lang, WEEKDAY_SHORT["ru"])
        for c, wd in enumerate(weekdays):
            lbl = QLabel(wd, self)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(f"font-size: 10px; font-weight: 600; color: {self._palette.text_muted};")
            self._grid.addWidget(lbl, 0, c)

        cal = calendar.Calendar(firstweekday=0)
        row_idx = 1
        col_idx = 0
        for d in cal.itermonthdates(self._year, self._month):
            btn = QPushButton(str(d.day), self)
            btn.setFixedSize(26, 26)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            in_month = d.month == self._month
            has_entry = d in self._marked_dates
            is_selected = d == self._selected_date

            if is_selected:
                style = (
                    f"background-color: {self._palette.accent}; color: #FFFFFF; "
                    f"border-radius: 13px; border: none; font-size: 11px; font-weight: 700;"
                )
            elif has_entry and in_month:
                style = (
                    f"background-color: {self._palette.accent_soft}; color: {self._palette.text_primary}; "
                    f"border-radius: 13px; border: 1px solid {self._palette.accent}; font-size: 11px; font-weight: 600;"
                )
            elif in_month:
                style = (
                    f"background: transparent; color: {self._palette.text_primary}; "
                    f"border-radius: 13px; border: none; font-size: 11px;"
                )
            else:
                style = (
                    f"background: transparent; color: {self._palette.text_muted}; "
                    f"border-radius: 13px; border: none; font-size: 10px;"
                )

            btn.setStyleSheet(style)
            btn.clicked.connect(lambda _c=False, dv=d: self._select_date(dv))
            self._grid.addWidget(btn, row_idx, col_idx)
            col_idx += 1
            if col_idx == 7:
                col_idx = 0
                row_idx += 1


class DiaryScreen(QWidget):
    """Экран «Дневник» с календарём, лентой, фильтрами и панелью AI-наблюдений."""

    newEntryRequested = Signal(str)  # необязательный заголовок из Вопроса дня
    editEntryRequested = Signal(dict)

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._palette = palette
        self._data: dict[str, Any] = {}
        self._selected_date: dt.date | None = None
        self._local_query = ""
        self._global_query = ""
        self._only_incomplete = False
        self._reduced_motion = False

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

        # Заголовок и кнопка "+ Новая запись"
        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t_col.setSpacing(4)
        self._title_lbl = QLabel(self._body)
        self._sub_lbl = QLabel(self._body)
        t_col.addWidget(self._title_lbl)
        t_col.addWidget(self._sub_lbl)
        hdr.addLayout(t_col, 1)

        self._new_btn = QPushButton(self._body)
        self._new_btn.setObjectName("PrimaryButton")
        self._new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._new_btn.clicked.connect(lambda: self.newEntryRequested.emit(""))
        hdr.addWidget(self._new_btn, alignment=Qt.AlignmentFlag.AlignTop)
        main.addLayout(hdr)

        # 3-колоночная компоновка
        cols = QHBoxLayout()
        cols.setSpacing(14)

        # Левая колонка: Календарь + Ты на связи + Вопрос дня
        left_col = QVBoxLayout()
        left_col.setSpacing(12)
        left_wrap = QWidget(self._body)
        left_wrap.setFixedWidth(240)
        left_wrap.setLayout(left_col)

        self._calendar_card = MonthCalendarCard(i18n, palette, parent=left_wrap)
        self._calendar_card.dateSelected.connect(self._on_date_selected)
        left_col.addWidget(self._calendar_card)

        self._connected_card = GlassCard(palette, variant="default", radius=20, hoverable=False, parent=left_wrap)
        cc_l = QVBoxLayout(self._connected_card)
        cc_l.setContentsMargins(16, 14, 16, 14)
        cc_l.setSpacing(8)
        self._conn_title = QLabel(self._connected_card)
        cc_l.addWidget(self._conn_title)

        nums_row = QHBoxLayout()
        self._conn_count = QLabel("0", self._connected_card)
        self._conn_count_lbl = QLabel(self._connected_card)
        self._conn_streak = QLabel("0", self._connected_card)
        self._conn_streak_lbl = QLabel(self._connected_card)
        c1 = QVBoxLayout()
        c1.setSpacing(1)
        c1.addWidget(self._conn_count)
        c1.addWidget(self._conn_count_lbl)
        c2 = QVBoxLayout()
        c2.setSpacing(1)
        c2.addWidget(self._conn_streak)
        c2.addWidget(self._conn_streak_lbl)
        nums_row.addLayout(c1, 1)
        nums_row.addLayout(c2, 1)
        cc_l.addLayout(nums_row)

        self._conn_note = QLabel(self._connected_card)
        self._conn_note.setWordWrap(True)
        self._conn_note.hide()
        cc_l.addWidget(self._conn_note)

        self._spark = SparkChartWidget(palette, parent=self._connected_card)
        cc_l.addWidget(self._spark)
        left_col.addWidget(self._connected_card)

        self._prompt_card = GlassCard(palette, variant="yellow", radius=20, parent=left_wrap)
        self._prompt_card.setCursor(Qt.CursorShape.PointingHandCursor)
        pc_l = QVBoxLayout(self._prompt_card)
        pc_l.setContentsMargins(16, 14, 16, 14)
        pc_l.setSpacing(6)
        self._prompt_badge = QLabel(self._prompt_card)
        self._prompt_text = QLabel(self._prompt_card)
        self._prompt_text.setWordWrap(True)
        self._prompt_hint = QLabel(self._prompt_card)
        pc_l.addWidget(self._prompt_badge)
        pc_l.addWidget(self._prompt_text)
        pc_l.addWidget(self._prompt_hint)
        self._prompt_card.mouseReleaseEvent = lambda _e: self.newEntryRequested.emit(self._i18n.t("diary_prompt_text"))  # type: ignore[method-assign]
        left_col.addWidget(self._prompt_card)
        left_col.addStretch(1)

        # Центральная колонка: Поиск, фильтры и лента записей
        center_col = QVBoxLayout()
        center_col.setSpacing(12)

        self._search_input = QLineEdit(self._body)
        self._search_input.textChanged.connect(self._on_search_changed)
        center_col.addWidget(self._search_input)

        f_row = QHBoxLayout()
        f_row.setSpacing(8)
        self._all_pill = QPushButton(self._body)
        self._all_pill.setObjectName("FilterPill")
        self._all_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self._all_pill.setProperty("active", True)
        self._all_pill.clicked.connect(self._reset_filters)

        self._incomplete_pill = QPushButton(self._body)
        self._incomplete_pill.setObjectName("FilterPill")
        self._incomplete_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self._incomplete_pill.setProperty("active", False)
        self._incomplete_pill.clicked.connect(self._toggle_incomplete_filter)

        self._mood_combo = QComboBox(self._body)
        self._mood_combo.currentIndexChanged.connect(lambda _i: self._rebuild_feed())

        self._interest_combo = QComboBox(self._body)
        self._interest_combo.currentIndexChanged.connect(lambda _i: self._rebuild_feed())

        self._sort_combo = QComboBox(self._body)
        self._sort_combo.currentIndexChanged.connect(lambda _i: self._rebuild_feed())

        f_row.addWidget(self._all_pill)
        f_row.addWidget(self._incomplete_pill)
        f_row.addWidget(self._mood_combo)
        f_row.addWidget(self._interest_combo)
        f_row.addStretch(1)
        f_row.addWidget(self._sort_combo)
        center_col.addLayout(f_row)

        self._feed_wrap = QWidget(self._body)
        self._feed_layout = QVBoxLayout(self._feed_wrap)
        self._feed_layout.setContentsMargins(0, 0, 0, 0)
        self._feed_layout.setSpacing(12)
        center_col.addWidget(self._feed_wrap)

        self._empty_card = EmptyStateCard("", "", "", palette, icon_glyph="✦", parent=self._body)
        self._empty_card.actionClicked.connect(self._on_empty_action)
        self._empty_card.hide()
        center_col.addWidget(self._empty_card)
        center_col.addStretch(1)

        # Правая колонка: AI-наблюдения + О чём пишешь чаще + Безопасное место
        right_col = QVBoxLayout()
        right_col.setSpacing(12)
        right_wrap = QWidget(self._body)
        right_wrap.setFixedWidth(258)
        right_wrap.setLayout(right_col)

        self._ai_card = GlassCard(palette, variant="lavender", radius=22, hoverable=False, parent=right_wrap)
        ai_l = QVBoxLayout(self._ai_card)
        ai_l.setContentsMargins(18, 18, 18, 18)
        ai_l.setSpacing(8)
        self._ai_title = QLabel(self._ai_card)
        self._ai_sub = QLabel(self._ai_card)
        self._ai_headline = QLabel(self._ai_card)
        self._ai_headline.setWordWrap(True)
        self._ai_p1 = QLabel(self._ai_card)
        self._ai_p1.setWordWrap(True)
        self._ai_p2 = QLabel(self._ai_card)
        self._ai_p2.setWordWrap(True)
        self._ai_note = QLabel(self._ai_card)
        self._ai_note.setWordWrap(True)
        ai_l.addWidget(self._ai_title)
        ai_l.addWidget(self._ai_sub)
        ai_l.addSpacing(4)
        ai_l.addWidget(self._ai_headline)
        ai_l.addWidget(self._ai_p1)
        ai_l.addWidget(self._ai_p2)
        ai_l.addSpacing(4)
        ai_l.addWidget(self._ai_note)
        right_col.addWidget(self._ai_card)

        self._topics_card = GlassCard(palette, variant="default", radius=20, hoverable=False, parent=right_wrap)
        tc_l = QVBoxLayout(self._topics_card)
        tc_l.setContentsMargins(18, 16, 18, 16)
        tc_l.setSpacing(10)
        self._topics_title = QLabel(self._topics_card)
        tc_l.addWidget(self._topics_title)
        self._topics_rows = QVBoxLayout()
        self._topics_rows.setSpacing(8)
        tc_l.addLayout(self._topics_rows)
        right_col.addWidget(self._topics_card)

        self._safe_card = GlassCard(palette, variant="sage", radius=20, hoverable=False, parent=right_wrap)
        sc_l = QVBoxLayout(self._safe_card)
        sc_l.setContentsMargins(18, 16, 18, 16)
        sc_l.setSpacing(6)
        self._safe_title = QLabel(self._safe_card)
        self._safe_body = QLabel(self._safe_card)
        self._safe_body.setWordWrap(True)
        sc_l.addWidget(self._safe_title)
        sc_l.addWidget(self._safe_body)
        right_col.addWidget(self._safe_card)
        right_col.addStretch(1)

        cols.addWidget(left_wrap)
        cols.addLayout(center_col, 1)
        cols.addWidget(right_wrap)
        main.addLayout(cols)

        self.set_palette(palette)
        self.retranslate()

    def set_data(self, data: dict[str, Any]) -> None:
        self._data = data
        entries = data.get("diary_entries") or []
        dates = {
            e["entry_date"]
            for e in entries
            if isinstance(e.get("entry_date"), dt.date)
        }
        self._calendar_card.set_marked_dates(dates)
        self._refresh_combos()
        self._refresh_stats_and_topics()
        self._rebuild_feed()

    def set_search_query(self, query: str) -> None:
        self._global_query = query.strip().lower()
        self._rebuild_feed()

    def _on_search_changed(self, text: str) -> None:
        self._local_query = text.strip().lower()
        self._rebuild_feed()

    def _on_date_selected(self, date_val: dt.date | None) -> None:
        self._selected_date = date_val
        self._rebuild_feed()

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = bool(reduced)
        self._empty_card.set_reduced_motion(self._reduced_motion)
        self._rebuild_feed()

    def _toggle_incomplete_filter(self) -> None:
        self._only_incomplete = not self._only_incomplete
        self._sync_filter_pills()
        self._rebuild_feed()

    def _sync_filter_pills(self) -> None:
        self._all_pill.setProperty("active", not self._only_incomplete)
        self._incomplete_pill.setProperty("active", self._only_incomplete)
        for b in (self._all_pill, self._incomplete_pill):
            b.style().unpolish(b)
            b.style().polish(b)

    def _has_active_filters(self) -> bool:
        return bool(
            self._only_incomplete
            or self._selected_date is not None
            or self._local_query
            or self._global_query
            or (self._mood_combo.currentData() or "all") != "all"
            or (self._interest_combo.currentData() or "all") != "all"
        )

    def _on_empty_action(self) -> None:
        if self._has_active_filters():
            self._reset_filters()
        else:
            self.newEntryRequested.emit("")

    def _reset_filters(self) -> None:
        self._only_incomplete = False
        self._selected_date = None
        self._global_query = ""
        self._search_input.clear()
        self._mood_combo.setCurrentIndex(0)
        self._interest_combo.setCurrentIndex(0)
        self._calendar_card._selected_date = None
        self._calendar_card._clear_btn.hide()
        self._calendar_card._rebuild_days()
        self._sync_filter_pills()
        self._rebuild_feed()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._calendar_card.set_palette(palette)
        self._connected_card.set_palette(palette)
        self._spark.set_palette(palette)
        self._prompt_card.set_palette(palette)
        self._ai_card.set_palette(palette)
        self._topics_card.set_palette(palette)
        self._safe_card.set_palette(palette)
        self._empty_card.set_palette(palette)

        self._title_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        self._sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._conn_title.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
        self._conn_count.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {palette.text_primary};")
        self._conn_streak.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {palette.text_primary};")
        self._conn_count_lbl.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._conn_streak_lbl.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._conn_note.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")

        self._prompt_badge.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {palette.accent};")
        self._prompt_text.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {palette.text_primary};")
        self._prompt_hint.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")

        self._ai_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {palette.text_primary};")
        self._ai_sub.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._ai_headline.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {palette.text_primary};")
        self._ai_p1.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._ai_p2.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._ai_note.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")

        self._topics_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {palette.text_primary};")
        self._safe_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {palette.accent};")
        self._safe_body.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")

        self._refresh_stats_and_topics()
        self._rebuild_feed()

    def retranslate(self) -> None:
        t = self._i18n.t
        self._title_lbl.setText(t("diary_title"))
        self._sub_lbl.setText(t("diary_subtitle"))
        self._new_btn.setText(t("diary_new_btn"))
        self._calendar_card.retranslate()
        self._conn_title.setText(t("diary_connected_title"))
        self._conn_count_lbl.setText(t("diary_total_days_lbl"))
        self._conn_streak_lbl.setText(t("diary_streak_days"))
        self._conn_note.setText(t("diary_streak_gentle_note"))
        self._incomplete_pill.setText(t("diary_filter_incomplete"))
        self._prompt_badge.setText(f"✦  {t('diary_prompt_badge')}")
        self._prompt_text.setText(t("diary_prompt_text"))
        self._prompt_hint.setText(t("diary_prompt_hint"))
        self._search_input.setPlaceholderText(f"🔍  {t('diary_search_ph')}")
        self._ai_title.setText(f"✦  {t('diary_ai_title')}")
        self._ai_sub.setText(t("diary_ai_sub"))
        self._topics_title.setText(t("diary_topics_title"))
        self._safe_title.setText(f"🔒  {t('diary_safe_title')}")
        self._safe_body.setText(t("diary_safe_body"))

        self._refresh_combos()
        self._refresh_stats_and_topics()
        self._rebuild_feed()

    def _refresh_combos(self) -> None:
        t = self._i18n.t
        lang = self._i18n.lang

        prev_mood = self._mood_combo.currentData() or "all"
        self._mood_combo.blockSignals(True)
        self._mood_combo.clear()
        self._mood_combo.addItem(t("mood_all"), "all")
        for mk in ("inspiration", "anticipation", "calm", "curiosity", "reflection"):
            self._mood_combo.addItem(t(f"mood_{mk}"), mk)
        idx = self._mood_combo.findData(prev_mood)
        self._mood_combo.setCurrentIndex(max(0, idx))
        self._mood_combo.blockSignals(False)

        prev_int = self._interest_combo.currentData() or "all"
        self._interest_combo.blockSignals(True)
        self._interest_combo.clear()
        self._interest_combo.addItem(t("diary_filter_interest"), "all")
        for item in self._data.get("interests") or []:
            label = item["title_kk"] if lang == "kk" else item["title_ru"]
            self._interest_combo.addItem(label, item["slug"])
        idx_i = self._interest_combo.findData(prev_int)
        self._interest_combo.setCurrentIndex(max(0, idx_i))
        self._interest_combo.blockSignals(False)

        prev_sort = self._sort_combo.currentData() or "newest"
        self._sort_combo.blockSignals(True)
        self._sort_combo.clear()
        self._sort_combo.addItem(t("diary_sort_newest"), "newest")
        self._sort_combo.addItem(t("diary_sort_oldest"), "oldest")
        idx_s = self._sort_combo.findData(prev_sort)
        self._sort_combo.setCurrentIndex(max(0, idx_s))
        self._sort_combo.blockSignals(False)

    def _refresh_stats_and_topics(self) -> None:
        t = self._i18n.t
        lang = self._i18n.lang
        entries = self._data.get("diary_entries") or []
        metrics = self._data.get("metrics") or {}
        user = self._data.get("user") or {}

        total_days = int(metrics.get("total_diary_days", 0))
        streak_days = int(metrics.get("streak_days", 0))
        self._all_pill.setText(f"{t('diary_filter_all')}  {len(entries)}")
        self._conn_count.setText(str(total_days))
        self._conn_streak.setText(str(streak_days))
        self._conn_note.setVisible(total_days > 0 and streak_days == 0)

        if user.get("personal_insights", True):
            self._ai_headline.setText(t("diary_ai_headline"))
            self._ai_p1.setText(t("diary_ai_p1"))
            self._ai_p2.setText(t("diary_ai_p2"))
            self._ai_note.setText(t("diary_ai_note"))
            self._ai_p1.show()
            self._ai_p2.show()
        else:
            self._ai_headline.setText(t("diary_ai_title"))
            self._ai_p1.setText(t("diary_ai_disabled"))
            self._ai_p2.hide()
            self._ai_note.setText("")

        while self._topics_rows.count():
            it = self._topics_rows.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        topics = metrics.get("top_topics") or []
        max_cnt = max((int(tp["count"]) for tp in topics), default=1) or 1
        colors = ["#3F6B55", "#C99A3B", "#7C64B8"]
        for i, tp in enumerate(topics):
            row_w = QWidget(self._topics_card)
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(10)
            lbl = QLabel(tp["kk"] if lang == "kk" else tp["ru"], row_w)
            lbl.setFixedWidth(105)
            lbl.setStyleSheet(f"font-size: 11px; color: {self._palette.text_secondary};")
            bar = CompassProgressBar(self._palette, color_hex=colors[i % len(colors)], height=6, parent=row_w)
            bar.set_progress(int(tp["count"]), max_cnt, animate=False)
            rl.addWidget(lbl)
            rl.addWidget(bar, 1)
            self._topics_rows.addWidget(row_w)

    def _rebuild_feed(self) -> None:
        while self._feed_layout.count():
            it = self._feed_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        entries = list(self._data.get("diary_entries") or [])
        interests_map = {
            str(it.get("slug", "")): it
            for it in (self._data.get("interests") or [])
        }
        mood_f = self._mood_combo.currentData() or "all"
        int_f = self._interest_combo.currentData() or "all"
        sort_f = self._sort_combo.currentData() or "newest"
        query = self._local_query or self._global_query

        if self._only_incomplete:
            filtered_inc: list[dict[str, Any]] = []
            for e in entries:
                slug = str(e.get("interest_slug") or "")
                linked = interests_map.get(slug)
                is_unfinished_interest = (
                    linked is not None
                    and str(linked.get("status", "")) != "completed"
                    and int(linked.get("progress_current", 0)) < int(linked.get("progress_total", 5))
                )
                is_short_thought = len(str(e.get("content", "")).strip()) < 60
                if is_unfinished_interest or is_short_thought:
                    filtered_inc.append(e)
            entries = filtered_inc

        if self._selected_date is not None:
            entries = [e for e in entries if e.get("entry_date") == self._selected_date]
        if mood_f != "all":
            entries = [e for e in entries if e.get("mood_key") == mood_f]
        if int_f != "all":
            entries = [e for e in entries if e.get("interest_slug") == int_f]
        if query:
            entries = [
                e
                for e in entries
                if query in (str(e.get("title", "")) + " " + str(e.get("content", ""))).lower()
            ]
        if sort_f == "oldest":
            entries.reverse()

        t = self._i18n.t
        lang = self._i18n.lang

        if len(entries) == 0:
            btn_txt = t("diary_empty_filtered_btn") if self._has_active_filters() else t("diary_empty_btn")
            self._empty_card.set_content(t("diary_empty_title"), t("diary_empty_desc"), btn_txt)
            self._empty_card.show()
            self._feed_wrap.hide()
            return

        self._empty_card.hide()
        self._feed_wrap.show()

        months = MONTH_NAMES.get(lang, MONTH_NAMES["ru"])
        mood_tones = {
            "inspiration": "mint",
            "anticipation": "yellow",
            "calm": "lavender",
            "curiosity": "teal",
            "reflection": "peach",
        }

        for entry in entries:
            card = GlassCard(self._palette, variant="default", radius=20, parent=self._feed_wrap)
            card.set_reduced_motion(self._reduced_motion)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(20, 16, 20, 16)
            cl.setSpacing(8)

            top = QHBoxLayout()
            d = entry.get("entry_date")
            if isinstance(d, dt.date):
                date_str = f"{d.day} {months[d.month - 1].lower()} {d.year}"
            else:
                date_str = str(d or "")
            date_lbl = QLabel(date_str, card)
            date_lbl.setStyleSheet(f"font-size: 11px; color: {self._palette.text_muted};")

            mk = str(entry.get("mood_key", "inspiration"))
            mood_pill = PillBadge(
                t(f"mood_{mk}"),
                self._palette,
                tone=mood_tones.get(mk, "mint"),
                parent=card,
            )
            top.addWidget(date_lbl)
            top.addStretch(1)
            top.addWidget(mood_pill)
            cl.addLayout(top)

            title = QLabel(str(entry.get("title", "")), card)
            title.setWordWrap(True)
            title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {self._palette.text_primary};")
            cl.addWidget(title)

            body = QLabel(str(entry.get("content", "")), card)
            body.setWordWrap(True)
            body.setStyleSheet(f"font-size: 13px; color: {self._palette.text_secondary};")
            cl.addWidget(body)

            bot = QHBoxLayout()
            tag_text = entry.get("interest_tag_kk" if lang == "kk" else "interest_tag_ru") or ""
            tag_pill = PillBadge(str(tag_text), self._palette, tone="neutral", parent=card)
            read_btn = QPushButton(f"{t('diary_read_btn')} ↗", card)
            read_btn.setObjectName("LinkButton")
            read_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            read_btn.clicked.connect(lambda _c=False, en=entry: self.editEntryRequested.emit(en))

            bot.addWidget(tag_pill)
            bot.addStretch(1)
            bot.addWidget(read_btn)
            cl.addLayout(bot)

            card.mouseReleaseEvent = lambda _e, en=entry: self.editEntryRequested.emit(en)  # type: ignore[method-assign]
            self._feed_layout.addWidget(card)
