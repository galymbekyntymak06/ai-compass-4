"""Экран «Тесты» (баннер, вкладки-фильтры, сетка из 6 тестов, запуск и результаты)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from i18n import I18nManager
from test_engine import normalize_answers
from theme import ThemePalette
from widgets.glass_card import EmptyStateCard, GlassCard, PillBadge
from widgets.illustrations import IconBadge, OrbitIllustration
from widgets.progress_bar import CompassProgressBar


class TestsScreen(QWidget):
    """Экран психологических и исследовательских тестов."""

    takeTestRequested = Signal(dict)
    viewResultRequested = Signal(dict)

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._palette = palette
        self._tests: list[dict[str, Any]] = []
        self._filter = "all"
        self._local_query = ""
        self._global_query = ""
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

        # Шапка
        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t_col.setSpacing(4)
        self._title_lbl = QLabel(self._body)
        self._sub_lbl = QLabel(self._body)
        t_col.addWidget(self._title_lbl)
        t_col.addWidget(self._sub_lbl)
        hdr.addLayout(t_col, 1)

        self._started_pill = PillBadge("", palette, tone="mint", parent=self._body)
        hdr.addWidget(self._started_pill, alignment=Qt.AlignmentFlag.AlignTop)
        main.addLayout(hdr)

        # Верхний мягкий баннер
        self._banner = GlassCard(palette, variant="lavender", radius=22, hoverable=False, parent=self._body)
        bl = QHBoxLayout(self._banner)
        bl.setContentsMargins(24, 20, 24, 20)
        b_txt = QVBoxLayout()
        b_txt.setSpacing(6)
        self._banner_title = QLabel(self._banner)
        self._banner_title.setWordWrap(True)
        self._banner_sub = QLabel(self._banner)
        self._banner_sub.setWordWrap(True)
        b_txt.addWidget(self._banner_title)
        b_txt.addWidget(self._banner_sub)
        self._orbit = OrbitIllustration(palette, size=88, parent=self._banner)
        bl.addLayout(b_txt, 1)
        bl.addWidget(self._orbit)
        main.addWidget(self._banner)

        # Поиск + вкладки-фильтры (включая «Незавершённые»)
        self._search_input = QLineEdit(self._body)
        self._search_input.textChanged.connect(self._on_local_search)
        main.addWidget(self._search_input)

        f_row = QHBoxLayout()
        f_row.setSpacing(8)
        self._filter_btns: dict[str, QPushButton] = {}
        for fk in ("all", "incomplete", "not_started", "in_progress", "completed"):
            btn = QPushButton(self._body)
            btn.setObjectName("FilterPill")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("active", fk == self._filter)
            btn.clicked.connect(lambda _c=False, k=fk: self._set_filter(k))
            self._filter_btns[fk] = btn
            f_row.addWidget(btn)

        f_row.addStretch(1)
        self._pace_lbl = QLabel(self._body)
        f_row.addWidget(self._pace_lbl)
        main.addLayout(f_row)

        # Сетка тестов 3x2
        self._grid_wrap = QWidget(self._body)
        self._grid = QGridLayout(self._grid_wrap)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(14)
        main.addWidget(self._grid_wrap)

        self._empty_card = EmptyStateCard("", "", "", palette, icon_glyph="✦", parent=self._body)
        self._empty_card.actionClicked.connect(self._reset_filters)
        self._empty_card.hide()
        main.addWidget(self._empty_card)

        main.addStretch(1)

        self.set_palette(palette)
        self.retranslate()

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = bool(reduced)
        self._empty_card.set_reduced_motion(self._reduced_motion)
        self._rebuild_grid()

    def set_data(self, tests: list[dict[str, Any]]) -> None:
        self._tests = tests
        self._update_counts_and_grid()

    def set_search_query(self, query: str) -> None:
        self._global_query = query.strip().lower()
        self._rebuild_grid()

    def _on_local_search(self, text: str) -> None:
        self._local_query = text.strip().lower()
        self._rebuild_grid()

    def _reset_filters(self) -> None:
        self._local_query = ""
        self._global_query = ""
        self._search_input.clear()
        self._set_filter("all")

    def _set_filter(self, fk: str) -> None:
        self._filter = fk
        for k, btn in self._filter_btns.items():
            btn.setProperty("active", k == fk)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._rebuild_grid()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._banner.set_palette(palette)
        self._orbit.set_palette(palette)
        self._started_pill.set_palette(palette)
        self._empty_card.set_palette(palette)
        self._title_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        self._sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._banner_title.setStyleSheet(f"font-size: 19px; font-weight: 700; color: {palette.text_primary};")
        self._banner_sub.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._pace_lbl.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")
        self._rebuild_grid()

    def retranslate(self) -> None:
        t = self._i18n.t
        self._title_lbl.setText(t("tests_title"))
        self._sub_lbl.setText(t("tests_subtitle"))
        self._banner_title.setText(t("tests_banner_title"))
        self._banner_sub.setText(t("tests_banner_sub"))
        self._search_input.setPlaceholderText(f"🔍  {t('tests_search_ph')}")
        self._pace_lbl.setText(t("tests_pace_note"))
        self._empty_card.set_content(t("tests_empty_title"), t("tests_empty_desc"), t("tests_empty_btn"))
        self._update_counts_and_grid()

    def _update_counts_and_grid(self) -> None:
        t = self._i18n.t
        total = len(self._tests)
        not_started = sum(1 for x in self._tests if x.get("status") == "not_started")
        in_prog = sum(1 for x in self._tests if x.get("status") == "in_progress")
        completed = sum(1 for x in self._tests if x.get("status") == "completed")
        incomplete = not_started + in_prog
        started = in_prog + completed

        self._started_pill.setText(t("tests_started_pill", started=started, total=total))
        self._filter_btns["all"].setText(f"{t('tests_filter_all')}  {total}")
        self._filter_btns["incomplete"].setText(f"{t('tests_filter_incomplete')}  {incomplete}")
        self._filter_btns["not_started"].setText(f"{t('tests_filter_not_started')}  {not_started}")
        self._filter_btns["in_progress"].setText(f"{t('tests_filter_in_progress')}  {in_prog}")
        self._filter_btns["completed"].setText(f"{t('tests_filter_completed')}  {completed}")
        self._rebuild_grid()

    def _rebuild_grid(self) -> None:
        while self._grid.count():
            it = self._grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        items = list(self._tests)
        if self._filter == "incomplete":
            items = [x for x in items if x.get("status") != "completed"]
        elif self._filter != "all":
            items = [x for x in items if x.get("status") == self._filter]

        query = self._local_query or self._global_query
        if query:
            items = [
                x
                for x in items
                if query in (x.get("title_ru", "") + " " + x.get("title_kk", "")).lower()
            ]

        t = self._i18n.t
        lang = self._i18n.lang

        if len(items) == 0:
            self._empty_card.set_content(t("tests_empty_title"), t("tests_empty_desc"), t("tests_empty_btn"))
            self._empty_card.show()
            self._grid_wrap.hide()
            return

        self._empty_card.hide()
        self._grid_wrap.show()

        for idx, item in enumerate(items):
            card = GlassCard(self._palette, variant="default", radius=22, parent=self._grid_wrap)
            card.set_reduced_motion(self._reduced_motion)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(20, 18, 20, 18)
            cl.setSpacing(12)

            top = QHBoxLayout()
            badge = IconBadge(
                str(item.get("icon_key", "sparkle")),
                str(item.get("accent_color", "mint")),
                self._palette,
                size=40,
                parent=card,
            )
            status = str(item.get("status", "not_started"))
            tone = "mint" if status == "completed" else ("yellow" if status == "in_progress" else "neutral")
            pill = PillBadge(t(f"tests_status_{status}"), self._palette, tone=tone, parent=card)
            top.addWidget(badge)
            top.addStretch(1)
            top.addWidget(pill)
            cl.addLayout(top)

            title = QLabel(item["title_kk"] if lang == "kk" else item["title_ru"], card)
            title.setWordWrap(True)
            title.setMinimumHeight(44)
            title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {self._palette.text_primary};")
            cl.addWidget(title)

            meta = QLabel(
                t("tests_meta", q=item["questions_count"], m=item["duration_minutes"]),
                card,
            )
            meta.setStyleSheet(f"font-size: 12px; color: {self._palette.text_muted};")
            cl.addWidget(meta)

            if status == "in_progress":
                q_total = max(1, int(item.get("questions_count", 6)))
                answered = len(normalize_answers(item.get("answers_json"), q_total))
                cur_step = min(q_total, max(answered, int(item.get("current_question", 0)) + 1))
                step_row = QHBoxLayout()
                step_row.setSpacing(8)
                step_lbl = QLabel(t("tests_step_progress", cur=cur_step, total=q_total), card)
                step_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {self._palette.text_secondary};")
                mini_bar = CompassProgressBar(self._palette, color_hex="#C99A3B", height=6, parent=card)
                mini_bar.set_progress(max(1, answered or cur_step), q_total, animate=False)
                step_row.addWidget(step_lbl)
                step_row.addWidget(mini_bar, 1)
                cl.addLayout(step_row)
            else:
                cl.addStretch(1)

            btn = QPushButton(card)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if status == "completed":
                btn.setObjectName("GlassButton")
                btn.setText(t("tests_btn_result"))
                btn.clicked.connect(lambda _c=False, it=item: self.viewResultRequested.emit(it))
            elif status == "in_progress":
                btn.setObjectName("PrimaryButton")
                btn.setText(f"{t('tests_btn_continue')}  →")
                btn.clicked.connect(lambda _c=False, it=item: self.takeTestRequested.emit(it))
            else:
                btn.setObjectName("PrimaryButton")
                btn.setText(f"{t('tests_btn_start')}  →")
                btn.clicked.connect(lambda _c=False, it=item: self.takeTestRequested.emit(it))
            cl.addWidget(btn)

            r, c = divmod(idx, 3)
            self._grid.addWidget(card, r, c)
