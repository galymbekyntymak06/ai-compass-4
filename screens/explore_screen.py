"""Экран «Исследование» (сетка карточек интересов, фильтры, сортировка и добавление)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from compass_planner import get_interest_next_step
from i18n import I18nManager
from theme import ThemePalette
from widgets.glass_card import EmptyStateCard, GlassCard, PillBadge
from widgets.illustrations import IconBadge
from widgets.progress_bar import CompassProgressBar


class ExploreScreen(QWidget):
    """Экран исследования интересов с фильтрацией и сортировкой."""

    addInterestRequested = Signal()
    exploreInterestRequested = Signal(dict)
    toggleSaveRequested = Signal(int)
    interestFocused = Signal(str)

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._palette = palette
        self._interests: list[dict[str, Any]] = []
        self._filter = "all"
        self._sort_mode = "newest"
        self._search_query = ""
        self._selected_slug = ""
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

        # Заголовок + кнопка "+ Добавить интерес"
        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t_col.setSpacing(4)
        self._title_lbl = QLabel(self._body)
        self._sub_lbl = QLabel(self._body)
        t_col.addWidget(self._title_lbl)
        t_col.addWidget(self._sub_lbl)
        hdr.addLayout(t_col, 1)

        self._add_btn = QPushButton(self._body)
        self._add_btn.setObjectName("PrimaryButton")
        self._add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_btn.clicked.connect(self.addInterestRequested.emit)
        hdr.addWidget(self._add_btn, alignment=Qt.AlignmentFlag.AlignTop)
        main.addLayout(hdr)

        # Панель фильтров и сортировки
        f_row = QHBoxLayout()
        f_row.setSpacing(8)
        self._filter_btns: dict[str, QPushButton] = {}
        for fk in ("all", "in_progress", "saved"):
            btn = QPushButton(self._body)
            btn.setObjectName("FilterPill")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("active", fk == self._filter)
            btn.clicked.connect(lambda _c=False, k=fk: self._set_filter(k))
            self._filter_btns[fk] = btn
            f_row.addWidget(btn)

        f_row.addStretch(1)
        self._sort_combo = QComboBox(self._body)
        self._sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        f_row.addWidget(self._sort_combo)
        main.addLayout(f_row)

        # Сетка 3x2 карточек интересов
        self._grid_wrap = QWidget(self._body)
        self._grid = QGridLayout(self._grid_wrap)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(14)
        main.addWidget(self._grid_wrap)

        self._empty_card = EmptyStateCard("", "", "", palette, icon_glyph="✦", parent=self._body)
        self._empty_card.actionClicked.connect(self._on_empty_action)
        self._empty_card.hide()
        main.addWidget(self._empty_card)

        self._footer_note = QLabel(self._body)
        self._footer_note.setWordWrap(True)
        main.addWidget(self._footer_note)
        main.addStretch(1)

        self.set_palette(palette)
        self.retranslate()

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = bool(reduced)
        self._empty_card.set_reduced_motion(self._reduced_motion)
        self._rebuild_grid()

    def set_data(self, interests: list[dict[str, Any]]) -> None:
        self._interests = interests
        self._rebuild_grid()

    def set_search_query(self, query: str) -> None:
        self._search_query = query.strip().lower()
        self._rebuild_grid()

    def _on_empty_action(self) -> None:
        if self._filter != "all" or self._search_query:
            self._search_query = ""
            self._set_filter("all")
        else:
            self.addInterestRequested.emit()

    def _set_filter(self, fk: str) -> None:
        self._filter = fk
        for k, btn in self._filter_btns.items():
            btn.setProperty("active", k == fk)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._rebuild_grid()

    def _on_sort_changed(self) -> None:
        self._sort_mode = str(self._sort_combo.currentData() or "newest")
        self._rebuild_grid()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._title_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        self._sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._empty_card.set_palette(palette)
        self._footer_note.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")
        self._rebuild_grid()

    def retranslate(self) -> None:
        t = self._i18n.t
        self._title_lbl.setText(t("explore_title"))
        self._sub_lbl.setText(t("explore_subtitle"))
        self._add_btn.setText(t("explore_add_btn"))
        self._filter_btns["all"].setText(t("explore_filter_all"))
        self._filter_btns["in_progress"].setText(t("explore_filter_progress"))
        self._filter_btns["saved"].setText(t("explore_filter_saved"))

        prev_sort = self._sort_mode
        self._sort_combo.blockSignals(True)
        self._sort_combo.clear()
        self._sort_combo.addItem(t("explore_sort_newest"), "newest")
        self._sort_combo.addItem(t("explore_sort_level"), "level")
        self._sort_combo.addItem(t("explore_sort_alpha"), "alpha")
        idx = self._sort_combo.findData(prev_sort)
        self._sort_combo.setCurrentIndex(max(0, idx))
        self._sort_combo.blockSignals(False)

        self._footer_note.setText(f"✦  {t('explore_footer_note')}")
        self._rebuild_grid()

    def _filtered_items(self) -> list[dict[str, Any]]:
        lang = self._i18n.lang
        items = list(self._interests)
        if self._filter == "in_progress":
            items = [i for i in items if i.get("status") == "in_progress"]
        elif self._filter == "saved":
            items = [i for i in items if bool(i.get("is_saved"))]

        if self._search_query:
            items = [
                i
                for i in items
                if self._search_query in (i.get("title_ru", "") + " " + i.get("title_kk", "") + " " + i.get("desc_ru", "") + " " + i.get("desc_kk", "")).lower()
            ]

        if self._sort_mode == "level":
            rank = {"high": 0, "growing": 1, "exploring": 2}
            items.sort(key=lambda x: rank.get(str(x.get("level_key", "exploring")), 9))
        elif self._sort_mode == "alpha":
            key = "title_kk" if lang == "kk" else "title_ru"
            items.sort(key=lambda x: str(x.get(key, "")).lower())
        else:
            items.sort(key=lambda x: int(x.get("id", 0)), reverse=False)
        return items

    def _rebuild_grid(self) -> None:
        while self._grid.count():
            it = self._grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        items = self._filtered_items()
        t = self._i18n.t
        lang = self._i18n.lang

        if len(items) == 0:
            has_filter = self._filter != "all" or bool(self._search_query)
            btn_txt = t("explore_empty_filtered_btn") if has_filter else t("explore_empty_btn")
            self._empty_card.set_content(t("explore_empty_title"), t("explore_empty_desc"), btn_txt)
            self._empty_card.show()
            self._grid_wrap.hide()
            return

        self._empty_card.hide()
        self._grid_wrap.show()

        for idx, item in enumerate(items):
            slug = str(item.get("slug", ""))
            is_selected = bool(self._selected_slug and slug == self._selected_slug)
            card = GlassCard(
                self._palette,
                variant="mint" if is_selected else "default",
                radius=22,
                parent=self._grid_wrap,
            )
            card.set_reduced_motion(self._reduced_motion)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(20, 18, 20, 18)
            cl.setSpacing(10)

            top = QHBoxLayout()
            badge = IconBadge(
                str(item.get("icon_key", "globe")),
                str(item.get("accent_color", "mint")),
                self._palette,
                size=40,
                parent=card,
            )
            status_key = str(item.get("status", "new"))
            status_tone = "lavender" if status_key == "saved" else ("mint" if status_key == "in_progress" else "neutral")
            status_pill = PillBadge(
                t(f"explore_status_{status_key}"),
                self._palette,
                tone=status_tone,
                parent=card,
            )
            top.addWidget(badge)
            top.addStretch(1)
            top.addWidget(status_pill)
            cl.addLayout(top)

            title = QLabel(item["title_kk"] if lang == "kk" else item["title_ru"], card)
            title.setWordWrap(True)
            title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {self._palette.text_primary};")
            desc = QLabel(item["desc_kk"] if lang == "kk" else item["desc_ru"], card)
            desc.setWordWrap(True)
            desc.setMinimumHeight(34)
            desc.setStyleSheet(f"font-size: 12px; color: {self._palette.text_secondary};")
            cl.addWidget(title)
            cl.addWidget(desc)

            # Конкретный следующий шаг по интересу
            step_info = get_interest_next_step(item)
            step_title = step_info["next_step_kk"] if lang == "kk" else step_info["next_step_ru"]
            next_lbl = QLabel(
                f"✦ {t('explore_next_step_prefix')} {step_title} ({t('weekly_mins', mins=step_info['duration_minutes'])})",
                card,
            )
            next_lbl.setWordWrap(True)
            next_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {self._palette.accent};")
            cl.addWidget(next_lbl)

            meta_row = QHBoxLayout()
            exp_lbl = QLabel(t("explore_experiments_word", n=item["experiments_count"]), card)
            exp_lbl.setStyleSheet(f"font-size: 11px; color: {self._palette.text_muted};")
            lvl_key = str(item.get("level_key", "exploring"))
            lvl_lbl = QLabel(t(f"explore_level_{lvl_key}"), card)
            lvl_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {badge.accent_hex()};")
            meta_row.addWidget(exp_lbl)
            meta_row.addStretch(1)
            meta_row.addWidget(lvl_lbl)
            cl.addLayout(meta_row)

            pbar = CompassProgressBar(self._palette, color_hex=badge.accent_hex(), height=6, parent=card)
            pbar.set_progress(int(item["progress_current"]), int(item["progress_total"]), animate=False)
            cl.addWidget(pbar)

            btns = QHBoxLayout()
            btns.setSpacing(8)
            go_btn = QPushButton(f"{t('explore_btn_go')}  →", card)
            go_btn.setObjectName("PrimaryButton")
            go_btn.setCursor(Qt.CursorShape.PointingHandCursor)

            def _on_explore(_c: bool = False, it: dict[str, Any] = item, s: str = slug) -> None:
                self._select_interest(s)
                self.exploreInterestRequested.emit(it)

            go_btn.clicked.connect(_on_explore)

            is_saved = bool(item.get("is_saved"))
            save_btn = QPushButton(t("explore_btn_saved") if is_saved else t("explore_btn_save"), card)
            save_btn.setObjectName("GlassButton")
            save_btn.setCursor(Qt.CursorShape.PointingHandCursor)

            def _on_save(_c: bool = False, iid: int = int(item["id"]), s: str = slug) -> None:
                self._select_interest(s)
                self.toggleSaveRequested.emit(iid)

            save_btn.clicked.connect(_on_save)

            btns.addWidget(go_btn, 1)
            btns.addWidget(save_btn)
            cl.addLayout(btns)

            card.mouseReleaseEvent = lambda _e, s=slug: self._select_interest(s)  # type: ignore[method-assign]
            r, c = divmod(idx, 3)
            self._grid.addWidget(card, r, c)

    def _select_interest(self, slug: str) -> None:
        if slug:
            self._selected_slug = slug
            self.interestFocused.emit(slug)
            self._rebuild_grid()
