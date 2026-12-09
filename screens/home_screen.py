"""Экран «Главная» (приветствие, задание на сегодня, AI-наблюдение, прогресс и маршрут)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from compass_planner import resolve_active_focus
from i18n import I18nManager
from theme import ThemePalette
from widgets.animated_label import CountUpLabel
from widgets.compass import CompassWidget
from widgets.glass_card import GlassCard, PillBadge
from widgets.illustrations import IconBadge
from widgets.progress_bar import CompassProgressBar, RouteStepper


class HomeScreen(QWidget):
    """Главный экран пространства роста AI Compass."""

    navigateRequested = Signal(str)
    dailyTaskActionRequested = Signal(str)
    exploreInterestRequested = Signal(dict)
    quickTestRequested = Signal()
    quickDiaryRequested = Signal()
    weeklyStatusRequested = Signal(int, str)
    weeklyReplaceRequested = Signal(int)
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
        self._data: dict[str, Any] = {}
        self._cards_to_theme: list[Any] = []
        self._reduced_motion = False
        self._focused_slug = ""
        self._compass_initialized = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        self._body = QWidget()
        scroll.setWidget(self._body)
        main = QVBoxLayout(self._body)
        main.setContentsMargins(6, 6, 12, 18)
        main.setSpacing(18)

        # Заголовок и приветствие
        top_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self._greeting_lbl = QLabel(self._body)
        self._subtitle_lbl = QLabel(self._body)
        title_col.addWidget(self._greeting_lbl)
        title_col.addWidget(self._subtitle_lbl)
        top_row.addLayout(title_col, 1)

        self._day_pill = PillBadge("", palette, tone="lavender", parent=self._body)
        top_row.addWidget(self._day_pill, alignment=Qt.AlignmentFlag.AlignTop)
        main.addLayout(top_row)

        # Первый ряд: Задание на сегодня (62%) + AI-наблюдение (38%)
        row1 = QHBoxLayout()
        row1.setSpacing(16)

        self._daily_card = GlassCard(palette, variant="mint", radius=24, parent=self._body)
        dc_l = QHBoxLayout(self._daily_card)
        dc_l.setContentsMargins(24, 22, 22, 22)
        dc_l.setSpacing(16)

        dc_left = QVBoxLayout()
        dc_left.setSpacing(8)
        self._daily_badge = PillBadge("", palette, tone="neutral", parent=self._daily_card)
        self._daily_title = QLabel(self._daily_card)
        self._daily_title.setWordWrap(True)
        self._daily_desc = QLabel(self._daily_card)
        self._daily_desc.setWordWrap(True)
        self._daily_reason = QLabel(self._daily_card)
        self._daily_reason.setWordWrap(True)
        self._daily_meta = QLabel(self._daily_card)

        dc_btns = QHBoxLayout()
        dc_btns.setSpacing(14)
        self._btn_start_exp = QPushButton(self._daily_card)
        self._btn_start_exp.setObjectName("PrimaryButton")
        self._btn_start_exp.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_start_exp.clicked.connect(self._on_daily_primary)

        # Второстепенное действие остаётся деликатной ссылкой, чтобы главный CTA был один
        self._btn_save_later = QPushButton(self._daily_card)
        self._btn_save_later.setObjectName("LinkButton")
        self._btn_save_later.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_save_later.clicked.connect(lambda: self.dailyTaskActionRequested.emit("saved"))

        dc_btns.addWidget(self._btn_start_exp)
        dc_btns.addWidget(self._btn_save_later)
        dc_btns.addStretch(1)

        dc_left.addWidget(self._daily_badge, alignment=Qt.AlignmentFlag.AlignLeft)
        dc_left.addWidget(self._daily_title)
        dc_left.addWidget(self._daily_desc)
        dc_left.addWidget(self._daily_reason)
        dc_left.addWidget(self._daily_meta)
        dc_left.addSpacing(2)
        dc_left.addLayout(dc_btns)

        compass_col = QVBoxLayout()
        compass_col.setSpacing(6)
        compass_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._compass = CompassWidget(palette, size=128, parent=self._daily_card)
        self._compass_focus_lbl = QLabel(self._daily_card)
        self._compass_focus_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._compass_focus_lbl.setWordWrap(True)
        self._compass_focus_lbl.setMaximumWidth(136)
        compass_col.addWidget(self._compass, alignment=Qt.AlignmentFlag.AlignCenter)
        compass_col.addWidget(self._compass_focus_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        dc_l.addLayout(dc_left, 1)
        dc_l.addLayout(compass_col)

        self._insight_card = GlassCard(palette, variant="lavender", radius=24, parent=self._body)
        ic_l = QVBoxLayout(self._insight_card)
        ic_l.setContentsMargins(22, 22, 22, 20)
        ic_l.setSpacing(10)
        self._insight_badge = PillBadge("", palette, tone="neutral", parent=self._insight_card)
        self._insight_title = QLabel(self._insight_card)
        self._insight_title.setWordWrap(True)
        self._insight_body = QLabel(self._insight_card)
        self._insight_body.setWordWrap(True)
        self._insight_more = QPushButton(self._insight_card)
        self._insight_more.setObjectName("LinkButton")
        self._insight_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self._insight_more.clicked.connect(lambda: self.navigateRequested.emit("diary"))

        ic_l.addWidget(self._insight_badge, alignment=Qt.AlignmentFlag.AlignLeft)
        ic_l.addWidget(self._insight_title)
        ic_l.addWidget(self._insight_body)
        ic_l.addStretch(1)
        ic_l.addWidget(self._insight_more, alignment=Qt.AlignmentFlag.AlignLeft)

        row1.addWidget(self._daily_card, 62)
        row1.addWidget(self._insight_card, 38)
        main.addLayout(row1)

        # Персональный план на неделю (2–3 небольших действия по 5–15 минут)
        self._weekly_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=self._body)
        wk_l = QVBoxLayout(self._weekly_card)
        wk_l.setContentsMargins(22, 18, 22, 18)
        wk_l.setSpacing(12)

        wk_hdr = QHBoxLayout()
        wk_hdr_txt = QVBoxLayout()
        wk_hdr_txt.setSpacing(2)
        self._weekly_title = QLabel(self._weekly_card)
        self._weekly_sub = QLabel(self._weekly_card)
        wk_hdr_txt.addWidget(self._weekly_title)
        wk_hdr_txt.addWidget(self._weekly_sub)
        self._weekly_pill = PillBadge("", palette, tone="mint", parent=self._weekly_card)
        wk_hdr.addLayout(wk_hdr_txt, 1)
        wk_hdr.addWidget(self._weekly_pill, alignment=Qt.AlignmentFlag.AlignTop)
        wk_l.addLayout(wk_hdr)

        self._weekly_rows = QVBoxLayout()
        self._weekly_rows.setSpacing(10)
        wk_l.addLayout(self._weekly_rows)
        main.addWidget(self._weekly_card)

        # Второй ряд: Продолжить исследование (65%) + Быстрый доступ (35%)
        row2 = QHBoxLayout()
        row2.setSpacing(16)

        cont_col = QVBoxLayout()
        cont_col.setSpacing(10)
        cont_hdr = QHBoxLayout()
        self._cont_title = QLabel(self._body)
        self._cont_all_btn = QPushButton(self._body)
        self._cont_all_btn.setObjectName("LinkButton")
        self._cont_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cont_all_btn.clicked.connect(lambda: self.navigateRequested.emit("explore"))
        cont_hdr.addWidget(self._cont_title)
        cont_hdr.addStretch(1)
        cont_hdr.addWidget(self._cont_all_btn)
        cont_col.addLayout(cont_hdr)

        self._cont_cards_row = QHBoxLayout()
        self._cont_cards_row.setSpacing(12)
        cont_col.addLayout(self._cont_cards_row)

        quick_col = QVBoxLayout()
        quick_col.setSpacing(10)
        self._quick_title = QLabel(self._body)
        quick_col.addWidget(self._quick_title)

        self._quick_test_card = self._build_quick_action_card(
            "sparkle", "lavender", self.quickTestRequested.emit, self._body
        )
        self._quick_diary_card = self._build_quick_action_card(
            "book", "yellow", self.quickDiaryRequested.emit, self._body
        )
        quick_col.addWidget(self._quick_test_card)
        quick_col.addWidget(self._quick_diary_card)
        quick_col.addStretch(1)

        row2.addLayout(cont_col, 65)
        row2.addLayout(quick_col, 35)
        main.addLayout(row2)

        # Третий ряд: Твой прогресс (34%) + Мой маршрут (66%)
        row3 = QHBoxLayout()
        row3.setSpacing(16)

        self._progress_card = GlassCard(palette, variant="default", radius=22, parent=self._body)
        pr_l = QVBoxLayout(self._progress_card)
        pr_l.setContentsMargins(20, 18, 20, 18)
        pr_l.setSpacing(12)

        pr_top = QHBoxLayout()
        self._pr_title = QLabel(self._progress_card)
        self._pr_week_badge = PillBadge("", palette, tone="neutral", parent=self._progress_card)
        pr_top.addWidget(self._pr_title)
        pr_top.addStretch(1)
        pr_top.addWidget(self._pr_week_badge)
        pr_l.addLayout(pr_top)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)
        self._stat_exp_num = CountUpLabel("0", self._progress_card)
        self._stat_exp_lbl = QLabel(self._progress_card)
        self._stat_int_num = CountUpLabel("0", self._progress_card)
        self._stat_int_lbl = QLabel(self._progress_card)
        self._stat_day_num = CountUpLabel("0", self._progress_card)
        self._stat_day_lbl = QLabel(self._progress_card)

        for num_l, cap_l in (
            (self._stat_exp_num, self._stat_exp_lbl),
            (self._stat_int_num, self._stat_int_lbl),
            (self._stat_day_num, self._stat_day_lbl),
        ):
            sc = QVBoxLayout()
            sc.setSpacing(2)
            sc.addWidget(num_l)
            sc.addWidget(cap_l)
            stats_row.addLayout(sc, 1)
        pr_l.addLayout(stats_row)

        self._pr_footer = QLabel(self._progress_card)
        self._pr_footer.setWordWrap(True)
        pr_l.addWidget(self._pr_footer)

        self._route_card = GlassCard(palette, variant="default", radius=22, parent=self._body)
        rt_l = QVBoxLayout(self._route_card)
        rt_l.setContentsMargins(22, 18, 22, 18)
        rt_l.setSpacing(10)

        rt_hdr = QHBoxLayout()
        self._rt_title = QLabel(self._route_card)
        self._rt_sub = QLabel(self._route_card)
        rt_hdr.addWidget(self._rt_title)
        rt_hdr.addStretch(1)
        rt_hdr.addWidget(self._rt_sub)
        rt_l.addLayout(rt_hdr)

        self._stepper = RouteStepper(palette, parent=self._route_card)
        rt_l.addWidget(self._stepper)

        row3.addWidget(self._progress_card, 34)
        row3.addWidget(self._route_card, 66)
        main.addLayout(row3)
        main.addStretch(1)

        self._cards_to_theme = [
            self._daily_card,
            self._daily_badge,
            self._compass,
            self._insight_card,
            self._insight_badge,
            self._day_pill,
            self._weekly_card,
            self._weekly_pill,
            self._progress_card,
            self._pr_week_badge,
            self._route_card,
            self._stepper,
            self._quick_test_card,
            self._quick_diary_card,
        ]
        self.set_palette(palette)
        self.retranslate()

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = bool(reduced)
        self._compass.set_reduced_motion(self._reduced_motion)
        for w in self._cards_to_theme:
            if hasattr(w, "set_reduced_motion"):
                w.set_reduced_motion(self._reduced_motion)

    def reset_compass(self) -> None:
        """Сбрасывает состояние компаса перед загрузкой дашборда нового пользователя."""
        self._focused_slug = ""
        self._compass_initialized = False
        self._compass.reset_needle()

    def focus_compass(self, slug: str, highlight: bool = True) -> None:
        """Плавно направляет стрелку CompassWidget к выбранному интересу или активному фокусу."""
        interests = self._data.get("interests") or []
        task = self._data.get("daily_task") or {}
        diary_entries = self._data.get("diary_entries") or []
        focus_info = resolve_active_focus(
            interests,
            task,
            diary_entries,
            preferred_slug=slug,
        )
        self._focused_slug = str(focus_info["slug"])
        self._compass.set_active_focus(
            self._focused_slug,
            interests,
            animate=not self._reduced_motion,
            highlight=highlight and not self._reduced_motion,
        )
        self._update_compass_focus_label(focus_info)

    def _update_compass_focus_label(self, focus_info: dict[str, Any] | None = None) -> None:
        lang = self._i18n.lang
        t = self._i18n.t
        if focus_info is None:
            focus_info = resolve_active_focus(
                self._data.get("interests") or [],
                self._data.get("daily_task") or {},
                self._data.get("diary_entries") or [],
                preferred_slug=self._focused_slug,
            )
        focus_name = str(focus_info.get("title_kk" if lang == "kk" else "title_ru") or "").strip()
        if not focus_name:
            focus_name = t("home_compass_focus_general")
        self._compass_focus_lbl.setText(t("home_compass_focus_lbl", focus=focus_name))
        self._compass_focus_lbl.show()

    def _build_quick_action_card(
        self,
        icon_key: str,
        tone: str,
        callback: Any,
        parent: QWidget,
    ) -> GlassCard:
        card = GlassCard(self._palette, variant="default", radius=16, parent=parent)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(12)

        badge = IconBadge(icon_key, tone, self._palette, size=34, parent=card)
        lbl = QLabel(card)
        btn = QPushButton("→", card)
        btn.setFlat(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(callback)

        row.addWidget(badge)
        row.addWidget(lbl, 1)
        row.addWidget(btn)

        card._icon_badge = badge  # type: ignore[attr-defined]
        card._label = lbl  # type: ignore[attr-defined]
        card._arrow = btn  # type: ignore[attr-defined]
        card.mouseReleaseEvent = lambda _e: callback()  # type: ignore[method-assign]
        return card

    def _on_daily_primary(self) -> None:
        task = self._data.get("daily_task") or {}
        status = task.get("status", "pending")
        next_status = "completed" if status == "started" else "started"
        self.dailyTaskActionRequested.emit(next_status)

    def set_data(self, data: dict[str, Any]) -> None:
        self._data = data
        self._refresh_content()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        for w in self._cards_to_theme:
            if hasattr(w, "set_palette"):
                w.set_palette(palette)

        self._greeting_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        self._subtitle_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._daily_title.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {palette.text_primary};")
        self._daily_desc.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._daily_reason.setStyleSheet(f"font-size: 12px; font-style: italic; color: {palette.accent};")
        self._daily_meta.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {palette.accent};")
        self._compass_focus_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {palette.text_secondary};")
        self._insight_title.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {palette.text_primary};")
        self._insight_body.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._weekly_title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {palette.text_primary};")
        self._weekly_sub.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._cont_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._quick_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._pr_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._pr_footer.setStyleSheet(f"font-size: 11px; color: {palette.accent}; font-weight: 600;")
        self._rt_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._rt_sub.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")

        for num_l in (self._stat_exp_num, self._stat_int_num, self._stat_day_num):
            num_l.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        for cap_l in (self._stat_exp_lbl, self._stat_int_lbl, self._stat_day_lbl):
            cap_l.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")

        for qc in (self._quick_test_card, self._quick_diary_card):
            qc._icon_badge.set_palette(palette)  # type: ignore[attr-defined]
            qc._label.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")  # type: ignore[attr-defined]
            qc._arrow.setStyleSheet(f"color: {palette.text_secondary}; border: none; font-size: 15px;")  # type: ignore[attr-defined]

        self._rebuild_weekly_plan()
        self._rebuild_continue_cards()

    def retranslate(self) -> None:
        t = self._i18n.t
        self._day_pill.setText(f"✦  {t('home_badge_day')}")
        self._insight_badge.setText(f"✦  {t('home_insight_badge')}")
        self._insight_more.setText(f"{t('home_insight_more')}   →")
        self._weekly_title.setText(t("home_weekly_title"))
        self._weekly_sub.setText(t("home_weekly_sub"))
        self._cont_title.setText(t("home_continue_title"))
        self._cont_all_btn.setText(f"{t('home_all_interests')} ↗")
        self._quick_title.setText(t("home_quick_title"))
        self._quick_test_card._label.setText(t("home_quick_test"))  # type: ignore[attr-defined]
        self._quick_diary_card._label.setText(t("home_quick_diary"))  # type: ignore[attr-defined]
        self._pr_title.setText(t("home_progress_title"))
        self._pr_week_badge.setText(t("home_progress_week"))
        self._stat_exp_lbl.setText(t("home_stat_experiments"))
        self._stat_int_lbl.setText(t("home_stat_interests"))
        self._stat_day_lbl.setText(t("diary_total_days_lbl"))
        self._rt_title.setText(t("home_route_title"))
        self._rt_sub.setText(t("home_route_subtitle"))
        self._refresh_content()

    def _refresh_content(self) -> None:
        t = self._i18n.t
        lang = self._i18n.lang
        user = self._data.get("user") or {}
        name = user.get("name", "Алина")
        task = self._data.get("daily_task") or {}
        metrics = self._data.get("metrics") or {}
        mins = int(task.get("duration_minutes", 5) or 5)

        self._greeting_lbl.setText(t("home_greeting", name=name))
        self._subtitle_lbl.setText(t("home_subtitle"))

        status = task.get("status", "pending")
        if status == "started":
            self._daily_badge.setText(t("home_daily_started_badge").upper())
            self._btn_start_exp.setText(f"{t('home_daily_complete')} ✓")
            self._btn_save_later.setVisible(True)
        elif status == "saved":
            self._daily_badge.setText(t("home_daily_saved_badge").upper())
            self._btn_start_exp.setText(f"{t('home_daily_try_5', mins=mins)} →")
            self._btn_save_later.setVisible(False)
        elif status == "completed":
            self._daily_badge.setText(t("home_daily_done_badge").upper())
            self._btn_start_exp.setText(f"{t('home_daily_done_badge')} ✓")
            self._btn_save_later.setVisible(False)
        else:
            self._daily_badge.setText(t("home_daily_badge"))
            self._btn_start_exp.setText(f"{t('home_daily_try_5', mins=mins)} →")
            self._btn_save_later.setVisible(True)

        self._btn_start_exp.setEnabled(status != "completed")
        self._btn_save_later.setText(t("home_daily_save"))

        self._daily_title.setText(
            task.get("title_kk" if lang == "kk" else "title_ru")
            or t("home_daily_badge")
        )
        self._daily_desc.setText(
            task.get("desc_kk" if lang == "kk" else "desc_ru") or ""
        )
        reason_txt = task.get("reason_kk" if lang == "kk" else "reason_ru") or ""
        if reason_txt:
            self._daily_reason.setText(f"✦  {t('home_daily_reason_prefix')} {reason_txt}")
            self._daily_reason.show()
        else:
            self._daily_reason.hide()

        self._daily_meta.setText(f"🕒  {t('home_daily_meta', mins=mins)}")

        # Плавное наведение компаса к текущему активному фокусу при загрузке дашборда
        focus_info = resolve_active_focus(
            self._data.get("interests") or [],
            task,
            self._data.get("diary_entries") or [],
            preferred_slug=self._focused_slug,
        )
        target_slug = str(focus_info["slug"])
        if not self._compass_initialized:
            self._compass_initialized = True
            self.focus_compass(target_slug, highlight=True)
        elif target_slug != self._compass.active_focus():
            self.focus_compass(target_slug, highlight=True)
        else:
            self._update_compass_focus_label(focus_info)

        # AI-наблюдение
        self._insight_title.setText(
            metrics.get("obs_title_kk" if lang == "kk" else "obs_title_ru")
            or t("home_insight_default_title")
        )
        self._insight_body.setText(
            metrics.get("obs_body_kk" if lang == "kk" else "obs_body_ru")
            or t("home_insight_default_body")
        )

        # Статистика и маршрут
        self._stat_exp_num.set_value(int(metrics.get("total_experiments", 0) or 0))
        self._stat_int_num.set_value(int(metrics.get("interests_count", 0) or 0))
        self._stat_day_num.set_value(
            int(metrics.get("total_diary_days", metrics.get("days_with_self", 0)) or 0)
        )
        self._pr_footer.setText(t("home_progress_footer", delta=3))

        self._stepper.set_data(
            int(metrics.get("route_step", 3)),
            [t("route_step_1"), t("route_step_2"), t("route_step_3"), t("route_step_4")],
        )
        self._rebuild_weekly_plan()
        self._rebuild_continue_cards()

    def _rebuild_weekly_plan(self) -> None:
        while self._weekly_rows.count():
            it = self._weekly_rows.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        plan = self._data.get("weekly_plan") or []
        done_cnt = sum(1 for x in plan if x.get("status") == "completed")
        self._weekly_pill.setText(f"{done_cnt} / {len(plan)}")

        t = self._i18n.t
        lang = self._i18n.lang

        for item in plan:
            item_id = int(item.get("id", 0))
            status = str(item.get("status", "pending"))
            is_done = status == "completed"
            is_skipped = status == "skipped_today"

            row_card = GlassCard(
                self._palette,
                variant="mint" if is_done else "default",
                radius=16,
                hoverable=not is_done,
                with_shadow=False,
                parent=self._weekly_card,
            )
            row_card.set_reduced_motion(self._reduced_motion)
            rl = QHBoxLayout(row_card)
            rl.setContentsMargins(16, 12, 16, 12)
            rl.setSpacing(12)

            info_col = QVBoxLayout()
            info_col.setSpacing(4)

            title_row = QHBoxLayout()
            title_row.setSpacing(8)
            title_txt = str(item.get("title_kk" if lang == "kk" else "title_ru") or "")
            t_lbl = QLabel(title_txt, row_card)
            t_lbl.setWordWrap(True)
            t_lbl.setStyleSheet(
                f"font-size: 14px; font-weight: 700; color: "
                f"{self._palette.text_muted if is_skipped else self._palette.text_primary};"
            )
            dur_pill = PillBadge(
                t("weekly_mins", mins=int(item.get("duration_minutes", 10))),
                self._palette,
                tone="lavender" if not is_done else "mint",
                parent=row_card,
            )
            title_row.addWidget(t_lbl, 1)
            title_row.addWidget(dur_pill)
            info_col.addLayout(title_row)

            reason_txt = str(item.get("reason_kk" if lang == "kk" else "reason_ru") or "")
            if reason_txt:
                r_lbl = QLabel(f"{t('weekly_reason_prefix')} {reason_txt}", row_card)
                r_lbl.setWordWrap(True)
                r_lbl.setStyleSheet(f"font-size: 12px; color: {self._palette.text_secondary};")
                info_col.addWidget(r_lbl)

            rl.addLayout(info_col, 1)

            actions_row = QHBoxLayout()
            actions_row.setSpacing(8)
            if is_done:
                done_badge = PillBadge(t("weekly_btn_done_badge"), self._palette, tone="mint", parent=row_card)
                actions_row.addWidget(done_badge)
            elif is_skipped:
                skip_badge = PillBadge(t("weekly_status_skipped"), self._palette, tone="yellow", parent=row_card)
                restore_btn = QPushButton(t("weekly_btn_restore"), row_card)
                restore_btn.setObjectName("GlassButton")
                restore_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                restore_btn.clicked.connect(lambda _c=False, iid=item_id: self.weeklyStatusRequested.emit(iid, "pending"))

                rep_btn = QPushButton(f"↻ {t('weekly_btn_replace')}", row_card)
                rep_btn.setObjectName("LinkButton")
                rep_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                rep_btn.clicked.connect(lambda _c=False, iid=item_id: self.weeklyReplaceRequested.emit(iid))

                actions_row.addWidget(skip_badge)
                actions_row.addWidget(restore_btn)
                actions_row.addWidget(rep_btn)
            else:
                done_btn = QPushButton(f"✓ {t('weekly_btn_done')}", row_card)
                done_btn.setObjectName("PrimaryButton")
                done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                done_btn.clicked.connect(lambda _c=False, iid=item_id: self.weeklyStatusRequested.emit(iid, "completed"))

                rep_btn = QPushButton(f"↻ {t('weekly_btn_replace')}", row_card)
                rep_btn.setObjectName("GlassButton")
                rep_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                rep_btn.clicked.connect(lambda _c=False, iid=item_id: self.weeklyReplaceRequested.emit(iid))

                skip_btn = QPushButton(t("weekly_btn_skip"), row_card)
                skip_btn.setObjectName("LinkButton")
                skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                skip_btn.clicked.connect(lambda _c=False, iid=item_id: self.weeklyStatusRequested.emit(iid, "skipped_today"))

                actions_row.addWidget(done_btn)
                actions_row.addWidget(rep_btn)
                actions_row.addWidget(skip_btn)

            rl.addLayout(actions_row)
            slug = str(item.get("interest_slug") or "general")
            if slug and slug != "general":
                row_card.mouseReleaseEvent = lambda _e, s=slug: self.focus_compass(s, highlight=True)  # type: ignore[method-assign]
            self._weekly_rows.addWidget(row_card)

    def _rebuild_continue_cards(self) -> None:
        while self._cont_cards_row.count():
            item = self._cont_cards_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        interests = self._data.get("interests") or []
        top_two = [i for i in interests if i.get("status") == "in_progress"][:2]
        if len(top_two) < 2:
            top_two = interests[:2]

        lang = self._i18n.lang
        t = self._i18n.t
        for item in top_two:
            card = GlassCard(self._palette, variant="default", radius=20, parent=self._body)
            card.set_reduced_motion(self._reduced_motion)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(18, 16, 18, 16)
            cl.setSpacing(10)

            top = QHBoxLayout()
            top.setSpacing(12)
            badge = IconBadge(
                str(item.get("icon_key", "globe")),
                str(item.get("accent_color", "mint")),
                self._palette,
                size=38,
                parent=card,
            )
            txt = QVBoxLayout()
            txt.setSpacing(2)
            title = QLabel(item["title_kk"] if lang == "kk" else item["title_ru"], card)
            title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {self._palette.text_primary};")
            desc = QLabel(item["desc_kk"] if lang == "kk" else item["desc_ru"], card)
            desc.setWordWrap(True)
            desc.setStyleSheet(f"font-size: 12px; color: {self._palette.text_secondary};")
            txt.addWidget(title)
            txt.addWidget(desc)
            top.addWidget(badge, alignment=Qt.AlignmentFlag.AlignTop)
            top.addLayout(txt, 1)
            cl.addLayout(top)

            bot = QHBoxLayout()
            bot.setSpacing(10)
            step_lbl = QLabel(
                t("home_step_progress", cur=item["progress_current"], total=item["progress_total"]),
                card,
            )
            step_lbl.setStyleSheet(f"font-size: 11px; color: {self._palette.text_muted};")
            pbar = CompassProgressBar(self._palette, color_hex=badge.accent_hex(), height=5, parent=card)
            pbar.set_progress(int(item["progress_current"]), int(item["progress_total"]), animate=False)
            arrow = QPushButton("→", card)
            arrow.setFlat(True)
            arrow.setStyleSheet(f"border: none; font-size: 15px; color: {self._palette.accent};")

            def _on_card_open(_c: bool = False, it: dict[str, Any] = item) -> None:
                self.focus_compass(str(it.get("slug", "")), highlight=True)
                self.interestFocused.emit(str(it.get("slug", "")))
                self.exploreInterestRequested.emit(it)

            arrow.clicked.connect(_on_card_open)
            bot.addWidget(step_lbl)
            bot.addWidget(pbar, 1)
            bot.addWidget(arrow)
            cl.addLayout(bot)

            card.mouseReleaseEvent = lambda _e, fn=_on_card_open: fn()  # type: ignore[method-assign]
            self._cont_cards_row.addWidget(card, 1)
