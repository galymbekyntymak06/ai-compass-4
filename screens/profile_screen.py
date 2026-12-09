"""Экран «Профиль» (карточка пользователя, статистика, интересы, компас, маршрут, темп и выход)."""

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

from i18n import I18nManager
from theme import ThemePalette
from widgets.glass_card import GlassCard, PillBadge
from widgets.illustrations import AvatarWidget
from widgets.progress_bar import CompassProgressBar, RouteStepper


class ProfileScreen(QWidget):
    """Экран профиля пользователя с выходом из аккаунта."""

    editProfileRequested = Signal()
    logoutRequested = Signal()
    navigateRequested = Signal(str)
    onboardingRequested = Signal()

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

        # Заголовок + кнопки "Редактировать профиль" и "Выйти"
        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t_col.setSpacing(4)
        self._title_lbl = QLabel(self._body)
        self._sub_lbl = QLabel(self._body)
        t_col.addWidget(self._title_lbl)
        t_col.addWidget(self._sub_lbl)
        hdr.addLayout(t_col, 1)

        self._logout_btn = QPushButton(self._body)
        self._logout_btn.setObjectName("GlassButton")
        self._logout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._logout_btn.clicked.connect(self.logoutRequested.emit)

        self._edit_btn = QPushButton(self._body)
        self._edit_btn.setObjectName("PrimaryButton")
        self._edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._edit_btn.clicked.connect(self.editProfileRequested.emit)

        hdr.addWidget(self._logout_btn, alignment=Qt.AlignmentFlag.AlignTop)
        hdr.addWidget(self._edit_btn, alignment=Qt.AlignmentFlag.AlignTop)
        main.addLayout(hdr)

        # Необязательный баннер для повторного прохождения знакомства, если пользователь пропустил его
        self._onb_banner = GlassCard(palette, variant="yellow", radius=18, hoverable=False, parent=self._body)
        ob_l = QHBoxLayout(self._onb_banner)
        ob_l.setContentsMargins(18, 12, 18, 12)
        ob_l.setSpacing(12)
        self._onb_banner_lbl = QLabel(self._onb_banner)
        self._onb_banner_lbl.setWordWrap(True)
        self._onb_banner_btn = QPushButton(self._onb_banner)
        self._onb_banner_btn.setObjectName("PrimaryButton")
        self._onb_banner_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._onb_banner_btn.clicked.connect(self.onboardingRequested.emit)
        ob_l.addWidget(self._onb_banner_lbl, 1)
        ob_l.addWidget(self._onb_banner_btn)
        self._onb_banner.hide()
        main.addWidget(self._onb_banner)

        # Верхний ряд: Карточка пользователя (62%) + Твой профиль % (38%)
        row1 = QHBoxLayout()
        row1.setSpacing(14)

        self._user_card = GlassCard(palette, variant="mint", radius=24, hoverable=False, parent=self._body)
        uc_l = QVBoxLayout(self._user_card)
        uc_l.setContentsMargins(24, 22, 24, 20)
        uc_l.setSpacing(12)

        uc_top = QHBoxLayout()
        uc_top.setSpacing(16)
        self._avatar = AvatarWidget("А", size=72, palette=palette, parent=self._user_card)
        u_info = QVBoxLayout()
        u_info.setSpacing(4)
        self._name_lbl = QLabel(self._user_card)
        self._email_lbl = QLabel(self._user_card)
        self._role_pill = PillBadge("", palette, tone="neutral", parent=self._user_card)
        u_info.addWidget(self._name_lbl)
        u_info.addWidget(self._email_lbl)
        u_info.addWidget(self._role_pill, alignment=Qt.AlignmentFlag.AlignLeft)
        uc_top.addWidget(self._avatar)
        uc_top.addLayout(u_info, 1)
        uc_l.addLayout(uc_top)

        self._bio_lbl = QLabel(self._user_card)
        self._bio_lbl.setWordWrap(True)
        uc_l.addWidget(self._bio_lbl)

        self._comp_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=self._body)
        cc_l = QVBoxLayout(self._comp_card)
        cc_l.setContentsMargins(22, 20, 22, 18)
        cc_l.setSpacing(10)
        cc_top = QHBoxLayout()
        self._comp_title = QLabel(self._comp_card)
        self._comp_pct = PillBadge("80%", palette, tone="mint", parent=self._comp_card)
        cc_top.addWidget(self._comp_title)
        cc_top.addStretch(1)
        cc_top.addWidget(self._comp_pct)
        cc_l.addLayout(cc_top)

        self._comp_desc = QLabel(self._comp_card)
        self._comp_desc.setWordWrap(True)
        cc_l.addWidget(self._comp_desc)
        self._comp_bar = CompassProgressBar(palette, height=7, parent=self._comp_card)
        cc_l.addWidget(self._comp_bar)
        cc_l.addStretch(1)

        self._goal_btn = QPushButton(self._comp_card)
        self._goal_btn.setObjectName("LinkButton")
        self._goal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._goal_btn.clicked.connect(self.editProfileRequested.emit)
        cc_l.addWidget(self._goal_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        row1.addWidget(self._user_card, 62)
        row1.addWidget(self._comp_card, 38)
        main.addLayout(row1)

        # Средний ряд: Статистика + Мои интересы (слева) и Мой внутренний компас (справа)
        row2 = QHBoxLayout()
        row2.setSpacing(14)

        left_mid = QVBoxLayout()
        left_mid.setSpacing(14)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        self._stat_cards: list[tuple[GlassCard, QLabel, QLabel]] = []
        for _ in range(3):
            sc = GlassCard(palette, variant="default", radius=18, parent=self._body)
            sl = QVBoxLayout(sc)
            sl.setContentsMargins(18, 16, 18, 16)
            sl.setSpacing(4)
            num_l = QLabel("0", sc)
            cap_l = QLabel("", sc)
            sl.addWidget(num_l)
            sl.addWidget(cap_l)
            stats_row.addWidget(sc, 1)
            self._stat_cards.append((sc, num_l, cap_l))
        left_mid.addLayout(stats_row)

        self._interests_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=self._body)
        ic_l = QVBoxLayout(self._interests_card)
        ic_l.setContentsMargins(20, 18, 20, 18)
        ic_l.setSpacing(10)
        ic_top = QHBoxLayout()
        self._my_int_title = QLabel(self._interests_card)
        self._all_int_btn = QPushButton(self._interests_card)
        self._all_int_btn.setObjectName("LinkButton")
        self._all_int_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._all_int_btn.clicked.connect(lambda: self.navigateRequested.emit("explore"))
        ic_top.addWidget(self._my_int_title)
        ic_top.addStretch(1)
        ic_top.addWidget(self._all_int_btn)
        ic_l.addLayout(ic_top)

        self._pills_row = QHBoxLayout()
        self._pills_row.setSpacing(8)
        ic_l.addLayout(self._pills_row)

        self._int_summary = QLabel(self._interests_card)
        self._int_summary.setWordWrap(True)
        ic_l.addWidget(self._int_summary)
        left_mid.addWidget(self._interests_card)

        self._compass_card = GlassCard(palette, variant="lavender", radius=22, hoverable=False, parent=self._body)
        cm_l = QVBoxLayout(self._compass_card)
        cm_l.setContentsMargins(22, 20, 22, 18)
        cm_l.setSpacing(10)
        self._cm_title = QLabel(self._compass_card)
        self._cm_sub = QLabel(self._compass_card)
        self._cm_main = QLabel(self._compass_card)
        self._cm_desc = QLabel(self._compass_card)
        self._cm_desc.setWordWrap(True)

        traits = QHBoxLayout()
        traits.setSpacing(8)
        self._trait_1 = PillBadge("", palette, tone="neutral", parent=self._compass_card)
        self._trait_2 = PillBadge("", palette, tone="neutral", parent=self._compass_card)
        traits.addWidget(self._trait_1)
        traits.addWidget(self._trait_2)
        traits.addStretch(1)

        self._cm_note = QLabel(self._compass_card)
        cm_l.addWidget(self._cm_title)
        cm_l.addWidget(self._cm_sub)
        cm_l.addWidget(self._cm_main)
        cm_l.addWidget(self._cm_desc)
        cm_l.addLayout(traits)
        cm_l.addStretch(1)
        cm_l.addWidget(self._cm_note)

        row2.addLayout(left_mid, 62)
        row2.addWidget(self._compass_card, 38)
        main.addLayout(row2)

        # Нижний ряд: Мой маршрут (62%) + Твой темп (38%)
        row3 = QHBoxLayout()
        row3.setSpacing(14)

        self._route_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=self._body)
        rt_l = QVBoxLayout(self._route_card)
        rt_l.setContentsMargins(22, 18, 22, 18)
        rt_l.setSpacing(10)
        rt_top = QHBoxLayout()
        self._rt_title = QLabel(self._route_card)
        self._rt_sub = QLabel(self._route_card)
        rt_top.addWidget(self._rt_title)
        rt_top.addStretch(1)
        rt_top.addWidget(self._rt_sub)
        rt_l.addLayout(rt_top)
        self._stepper = RouteStepper(palette, parent=self._route_card)
        rt_l.addWidget(self._stepper)

        self._pace_card = GlassCard(palette, variant="default", radius=22, hoverable=False, parent=self._body)
        pc_l = QVBoxLayout(self._pace_card)
        pc_l.setContentsMargins(22, 18, 22, 18)
        pc_l.setSpacing(8)
        self._pace_title = QLabel(self._pace_card)
        self._pace_value = QLabel(self._pace_card)
        self._pace_desc = QLabel(self._pace_card)
        self._pace_desc.setWordWrap(True)
        self._pace_edit = QPushButton(self._pace_card)
        self._pace_edit.setObjectName("LinkButton")
        self._pace_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pace_edit.clicked.connect(lambda: self.navigateRequested.emit("settings"))
        pc_l.addWidget(self._pace_title)
        pc_l.addWidget(self._pace_value)
        pc_l.addWidget(self._pace_desc)
        pc_l.addStretch(1)
        pc_l.addWidget(self._pace_edit, alignment=Qt.AlignmentFlag.AlignLeft)

        row3.addWidget(self._route_card, 62)
        row3.addWidget(self._pace_card, 38)
        main.addLayout(row3)
        main.addStretch(1)

        self.set_palette(palette)
        self.retranslate()

    def set_data(self, data: dict[str, Any]) -> None:
        self._data = data
        self._refresh_content()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        for w in (
            self._onb_banner,
            self._user_card,
            self._avatar,
            self._role_pill,
            self._comp_card,
            self._comp_pct,
            self._comp_bar,
            self._interests_card,
            self._compass_card,
            self._trait_1,
            self._trait_2,
            self._route_card,
            self._stepper,
            self._pace_card,
        ):
            w.set_palette(palette)

        for sc, num_l, cap_l in self._stat_cards:
            sc.set_palette(palette)
            num_l.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {palette.text_primary};")
            cap_l.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")

        self._title_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        self._sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._onb_banner_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {palette.text_primary};")
        self._name_lbl.setStyleSheet(f"font-size: 21px; font-weight: 700; color: {palette.text_primary};")
        self._email_lbl.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._bio_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._comp_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._comp_desc.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._my_int_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._int_summary.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._cm_title.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
        self._cm_sub.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._cm_main.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {palette.text_primary};")
        self._cm_desc.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")
        self._cm_note.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._rt_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._rt_sub.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")
        self._pace_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {palette.text_primary};")
        self._pace_value.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {palette.accent};")
        self._pace_desc.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")

        self._refresh_content()

    def retranslate(self) -> None:
        t = self._i18n.t
        self._title_lbl.setText(t("profile_title"))
        self._sub_lbl.setText(t("profile_subtitle"))
        self._onb_banner_lbl.setText(t("profile_onboarding_banner"))
        self._onb_banner_btn.setText(t("profile_onboarding_btn"))
        self._edit_btn.setText(t("profile_edit_btn"))
        self._logout_btn.setText(t("profile_logout_btn"))
        self._comp_title.setText(t("profile_completion_title"))
        self._comp_desc.setText(t("profile_completion_desc"))
        self._goal_btn.setText(f"{t('profile_add_goal')}  →")
        self._my_int_title.setText(t("profile_my_interests"))
        self._all_int_btn.setText(f"{t('home_all_interests')} ↗")
        self._int_summary.setText(t("profile_interests_summary"))
        self._cm_title.setText(f"✦  {t('profile_compass_title')}")
        self._cm_sub.setText(t("profile_compass_sub"))
        self._cm_main.setText(t("profile_compass_main"))
        self._cm_desc.setText(t("profile_compass_desc"))
        self._trait_1.setText(t("profile_trait_1"))
        self._trait_2.setText(t("profile_trait_2"))
        self._cm_note.setText(t("profile_compass_note"))
        self._rt_title.setText(t("home_route_title"))
        self._rt_sub.setText(t("home_route_subtitle"))
        self._pace_title.setText(t("profile_pace_title"))
        self._pace_desc.setText(t("profile_pace_desc"))
        self._pace_edit.setText(f"{t('profile_pace_edit')}  →")
        self._refresh_content()

    def _refresh_content(self) -> None:
        t = self._i18n.t
        lang = self._i18n.lang
        user = self._data.get("user") or {}
        metrics = self._data.get("metrics") or {}
        interests = self._data.get("interests") or []
        self._onb_banner.setVisible(bool(user.get("onboarding_skipped")) and not bool(user.get("onboarding_completed")))

        name = str(user.get("name", "Алина"))
        self._avatar.set_name(name)
        self._name_lbl.setText(name)
        self._email_lbl.setText(str(user.get("email", "")))
        role = user.get("role_badge_kk" if lang == "kk" else "role_badge_ru") or ""
        self._role_pill.setText(f"✦  {role}")
        self._bio_lbl.setText(str(user.get("bio") or t("profile_default_bio")))

        pct = int(metrics.get("profile_completion", 80))
        self._comp_pct.setText(f"{pct}%")
        self._comp_bar.set_progress(pct, 100, animate=False)

        tests_done = int(metrics.get("tests_completed", 0))
        self._stat_cards[0][1].setText(str(metrics.get("total_experiments", 0)))
        self._stat_cards[0][2].setText(t("home_stat_experiments"))
        self._stat_cards[1][1].setText(str(metrics.get("interests_count", 0)))
        self._stat_cards[1][2].setText(t("home_stat_interests"))
        self._stat_cards[2][1].setText(str(tests_done))
        self._stat_cards[2][2].setText(t("profile_tests_done") if tests_done == 1 else t("profile_tests_done_many"))

        while self._pills_row.count():
            it = self._pills_row.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        tones = ["mint", "yellow", "lavender"]
        for idx, item in enumerate(interests[:3]):
            lbl = item["title_kk"] if lang == "kk" else item["title_ru"]
            self._pills_row.addWidget(PillBadge(lbl, self._palette, tone=tones[idx % 3], parent=self._interests_card))
        if len(interests) > 3:
            self._pills_row.addWidget(
                PillBadge(t("profile_more_interests", n=len(interests) - 3), self._palette, tone="neutral", parent=self._interests_card)
            )
        self._pills_row.addStretch(1)

        compass = metrics.get("compass") or {}
        if compass:
            self._cm_main.setText(
                str(compass.get("title_kk" if lang == "kk" else "title_ru") or t("profile_compass_main"))
            )
            self._cm_desc.setText(
                str(compass.get("desc_kk" if lang == "kk" else "desc_ru") or t("profile_compass_desc"))
            )
            c_traits = compass.get("traits") or []
            if len(c_traits) >= 1:
                self._trait_1.setText(t(f"trait_{c_traits[0]}"))
            if len(c_traits) >= 2:
                self._trait_2.setText(t(f"trait_{c_traits[1]}"))

        self._stepper.set_data(
            int(metrics.get("route_step", 3)),
            [t("route_step_1"), t("route_step_2"), t("route_step_3"), t("route_step_4")],
        )
        self._pace_value.setText(t("profile_pace_value", mins=int(user.get("daily_pace_minutes", 15))))
