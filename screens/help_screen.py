"""Экран «Помощь» (поиск по статьям, 4 категории, раскрывающиеся FAQ, обращение в поддержку)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from i18n import HELP_FAQS, I18nManager
from theme import ThemePalette
from widgets.glass_card import GlassCard
from widgets.illustrations import IconBadge, QuestionIllustration


class FaqAccordionItem(GlassCard):
    """Раскрывающийся элемент списка частых вопросов."""

    def __init__(
        self,
        question: str,
        answer: str,
        palette: ThemePalette,
        expanded: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, variant="default", radius=18, parent=parent)
        self._expanded = expanded
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.setSpacing(8)

        top = QHBoxLayout()
        self._q_lbl = QLabel(question, self)
        self._q_lbl.setWordWrap(True)
        self._toggle_lbl = QLabel("−" if expanded else "+", self)
        self._toggle_lbl.setFixedWidth(20)
        self._toggle_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(self._q_lbl, 1)
        top.addWidget(self._toggle_lbl)
        layout.addLayout(top)

        self._a_lbl = QLabel(answer, self)
        self._a_lbl.setWordWrap(True)
        self._a_lbl.setVisible(expanded)
        layout.addWidget(self._a_lbl)

        self.set_palette(palette)

    def mouseReleaseEvent(self, _event: object) -> None:
        self._expanded = not self._expanded
        self._a_lbl.setVisible(self._expanded)
        self._toggle_lbl.setText("−" if self._expanded else "+")

    def set_palette(self, palette: ThemePalette) -> None:
        super().set_palette(palette)
        self._q_lbl.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {palette.text_primary};")
        self._toggle_lbl.setStyleSheet(f"font-size: 18px; font-weight: 500; color: {palette.text_muted};")
        self._a_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")


class HelpScreen(QWidget):
    """Экран «Помощь» с поиском, категориями, FAQ и формой поддержки."""

    supportRequested = Signal()

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._palette = palette
        self._active_category = "all"
        self._query = ""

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
        self._near_lbl = QLabel(self._body)
        hdr.addWidget(self._near_lbl, alignment=Qt.AlignmentFlag.AlignTop)
        main.addLayout(hdr)

        # Мятный баннер с поиском
        self._banner = GlassCard(palette, variant="mint", radius=24, hoverable=False, parent=self._body)
        bl = QHBoxLayout(self._banner)
        bl.setContentsMargins(24, 22, 24, 22)
        bl.setSpacing(18)

        b_left = QVBoxLayout()
        b_left.setSpacing(8)
        self._b_title = QLabel(self._banner)
        self._b_sub = QLabel(self._banner)
        self._search_input = QLineEdit(self._banner)
        self._search_input.setFixedHeight(40)
        self._search_input.textChanged.connect(self._on_search)
        b_left.addWidget(self._b_title)
        b_left.addWidget(self._b_sub)
        b_left.addWidget(self._search_input)
        self._q_ill = QuestionIllustration(palette, size=88, parent=self._banner)
        bl.addLayout(b_left, 1)
        bl.addWidget(self._q_ill)
        main.addWidget(self._banner)

        # 4 карточки категорий
        cats_row = QHBoxLayout()
        cats_row.setSpacing(12)
        self._cat_cards: list[tuple[str, GlassCard, IconBadge, QLabel, QLabel, QLabel]] = []
        cat_specs = [
            ("first", "explore", "mint", "3"),
            ("tests", "book", "yellow", "6"),
            ("diary", "sparkle", "lavender", "4"),
            ("account", "lock", "teal", "5"),
        ]
        for cat_key, icon_key, tone, cnt in cat_specs:
            card = GlassCard(palette, variant="default", radius=18, parent=self._body)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            cl = QHBoxLayout(card)
            cl.setContentsMargins(16, 14, 16, 14)
            cl.setSpacing(12)
            badge = IconBadge(icon_key, tone, palette, size=36, parent=card)
            tc = QVBoxLayout()
            tc.setSpacing(2)
            t1 = QLabel(card)
            t2 = QLabel(card)
            t2.setProperty("cnt", cnt)
            tc.addWidget(t1)
            tc.addWidget(t2)
            arr = QLabel("→", card)
            cl.addWidget(badge)
            cl.addLayout(tc, 1)
            cl.addWidget(arr)
            card.mouseReleaseEvent = lambda _e, ck=cat_key: self._toggle_category(ck)  # type: ignore[method-assign]
            cats_row.addWidget(card, 1)
            self._cat_cards.append((cat_key, card, badge, t1, t2, arr))
        main.addLayout(cats_row)

        # Нижние 2 колонки: FAQ (64%) + Поддержка и дисклеймер (36%)
        bot_cols = QHBoxLayout()
        bot_cols.setSpacing(16)

        faq_col = QVBoxLayout()
        faq_col.setSpacing(10)
        faq_hdr = QHBoxLayout()
        self._faq_title = QLabel(self._body)
        self._view_all_btn = QPushButton(self._body)
        self._view_all_btn.setObjectName("LinkButton")
        self._view_all_btn.clicked.connect(lambda: self._toggle_category("all"))
        faq_hdr.addWidget(self._faq_title)
        faq_hdr.addStretch(1)
        faq_hdr.addWidget(self._view_all_btn)
        faq_col.addLayout(faq_hdr)

        self._faq_list_wrap = QWidget(self._body)
        self._faq_list_layout = QVBoxLayout(self._faq_list_wrap)
        self._faq_list_layout.setContentsMargins(0, 0, 0, 0)
        self._faq_list_layout.setSpacing(10)
        faq_col.addWidget(self._faq_list_wrap)
        faq_col.addStretch(1)

        right_col = QVBoxLayout()
        right_col.setSpacing(12)
        right_wrap = QWidget(self._body)
        right_wrap.setFixedWidth(300)
        right_wrap.setLayout(right_col)

        self._support_card = GlassCard(palette, variant="lavender", radius=22, hoverable=False, parent=right_wrap)
        sp_l = QVBoxLayout(self._support_card)
        sp_l.setContentsMargins(22, 20, 22, 20)
        sp_l.setSpacing(10)
        self._sp_title = QLabel(self._support_card)
        self._sp_desc = QLabel(self._support_card)
        self._sp_desc.setWordWrap(True)
        self._sp_btn = QPushButton(self._support_card)
        self._sp_btn.setObjectName("PrimaryButton")
        self._sp_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sp_btn.clicked.connect(self.supportRequested.emit)
        self._sp_note = QLabel(self._support_card)
        self._sp_note.setWordWrap(True)
        sp_l.addWidget(self._sp_title)
        sp_l.addWidget(self._sp_desc)
        sp_l.addWidget(self._sp_btn)
        sp_l.addWidget(self._sp_note)
        right_col.addWidget(self._support_card)

        self._disc_card = GlassCard(palette, variant="yellow", radius=20, hoverable=False, parent=right_wrap)
        dc_l = QVBoxLayout(self._disc_card)
        dc_l.setContentsMargins(20, 16, 20, 16)
        dc_l.setSpacing(6)
        self._dc_title = QLabel(self._disc_card)
        self._dc_body = QLabel(self._disc_card)
        self._dc_body.setWordWrap(True)
        dc_l.addWidget(self._dc_title)
        dc_l.addWidget(self._dc_body)
        right_col.addWidget(self._disc_card)
        right_col.addStretch(1)

        bot_cols.addLayout(faq_col, 1)
        bot_cols.addWidget(right_wrap)
        main.addLayout(bot_cols)

        self.set_palette(palette)
        self.retranslate()

    def set_search_query(self, query: str) -> None:
        self._search_input.setText(query)

    def _on_search(self, text: str) -> None:
        self._query = text.strip().lower()
        self._rebuild_faqs()

    def _toggle_category(self, cat_key: str) -> None:
        if cat_key == "all" or self._active_category == cat_key:
            self._active_category = "all"
        else:
            self._active_category = cat_key
        for k, card, _b, _t1, _t2, _arr in self._cat_cards:
            card.set_variant("mint" if k == self._active_category else "default")
        self._rebuild_faqs()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._banner.set_palette(palette)
        self._q_ill.set_palette(palette)
        self._support_card.set_palette(palette)
        self._disc_card.set_palette(palette)

        self._title_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {palette.text_primary};")
        self._sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._near_lbl.setStyleSheet(f"font-size: 12px; color: {palette.text_muted};")
        self._b_title.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {palette.text_primary};")
        self._b_sub.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._faq_title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {palette.text_primary};")
        self._sp_title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {palette.text_primary};")
        self._sp_desc.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
        self._sp_note.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
        self._dc_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {palette.text_primary};")
        self._dc_body.setStyleSheet(f"font-size: 12px; color: {palette.text_secondary};")

        for _k, card, badge, t1, t2, arr in self._cat_cards:
            card.set_palette(palette)
            badge.set_palette(palette)
            t1.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary};")
            t2.setStyleSheet(f"font-size: 11px; color: {palette.text_muted};")
            arr.setStyleSheet(f"font-size: 14px; color: {palette.text_secondary};")

        self._rebuild_faqs()

    def retranslate(self) -> None:
        t = self._i18n.t
        self._title_lbl.setText(t("help_title"))
        self._sub_lbl.setText(t("help_subtitle"))
        self._near_lbl.setText(t("help_we_near"))
        self._b_title.setText(t("help_banner_title"))
        self._b_sub.setText(t("help_banner_sub"))
        self._search_input.setPlaceholderText(f"🔍  {t('help_search_ph')}")
        self._faq_title.setText(t("help_faq_title"))
        self._view_all_btn.setText(f"{t('help_view_all')} ↗")
        self._sp_title.setText(f"✦  {t('help_no_answer_title')}")
        self._sp_desc.setText(t("help_no_answer_desc"))
        self._sp_btn.setText(f"{t('help_write_support')} →")
        self._sp_note.setText(t("help_support_note"))
        self._dc_title.setText(t("help_disclaimer_title"))
        self._dc_body.setText(t("help_disclaimer_body"))

        cat_names = {
            "first": t("help_cat_first"),
            "tests": t("help_cat_tests"),
            "diary": t("help_cat_diary"),
            "account": t("help_cat_account"),
        }
        for k, _card, _b, t1, t2, _arr in self._cat_cards:
            t1.setText(cat_names[k])
            cnt = int(t2.property("cnt") or 3)
            key = "help_articles_count_5" if cnt >= 5 else "help_articles_count"
            t2.setText(t(key, n=cnt))

        self._rebuild_faqs()

    def _rebuild_faqs(self) -> None:
        while self._faq_list_layout.count():
            it = self._faq_list_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        lang = self._i18n.lang
        items = list(HELP_FAQS)
        if self._active_category != "all":
            items = [x for x in items if x["category"] == self._active_category]
        if self._query:
            items = [
                x
                for x in items
                if self._query in (x["q_ru"] + " " + x["a_ru"] + " " + x["q_kk"] + " " + x["a_kk"]).lower()
            ]

        for idx, item in enumerate(items):
            q = item["q_kk"] if lang == "kk" else item["q_ru"]
            a = item["a_kk"] if lang == "kk" else item["a_ru"]
            faq_w = FaqAccordionItem(q, a, self._palette, expanded=(idx == 0), parent=self._faq_list_wrap)
            self._faq_list_layout.addWidget(faq_w)
