"""Верхняя панель приложения: хлебные крошки, поиск, уведомления и профиль."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QWidget,
)

from i18n import I18nManager
from theme import ThemePalette
from widgets.illustrations import AvatarWidget


class TopBar(QWidget):
    """Верхняя панель навигации со строкой поиска, колокольчиком и меню пользователя."""

    searchSubmitted = Signal(str)
    navigateRequested = Signal(str)
    logoutRequested = Signal()

    def __init__(
        self,
        i18n: I18nManager,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._palette = palette
        self._section_key = "nav_home"
        self.setFixedHeight(58)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 8)
        layout.setSpacing(12)

        # Хлебные крошки
        self._crumb_root = QLabel(self)
        self._crumb_sep = QLabel("/", self)
        self._crumb_section = QLabel(self)
        layout.addWidget(self._crumb_root)
        layout.addWidget(self._crumb_sep)
        layout.addWidget(self._crumb_section)
        layout.addStretch(1)

        # Поле глобального поиска
        self._search_input = QLineEdit(self)
        self._search_input.setFixedWidth(280)
        self._search_input.setFixedHeight(36)
        self._search_input.returnPressed.connect(
            lambda: self.searchSubmitted.emit(self._search_input.text().strip())
        )
        layout.addWidget(self._search_input)

        # Горячая клавиша Ctrl+K / Cmd+K для фокуса в поиске
        shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        shortcut.activated.connect(self._search_input.setFocus)

        # Кнопка уведомлений (колокольчик)
        self._bell_btn = QPushButton("🔔", self)
        self._bell_btn.setObjectName("GlassButton")
        self._bell_btn.setFixedSize(36, 36)
        self._bell_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._bell_btn.clicked.connect(self._show_notifications_menu)
        layout.addWidget(self._bell_btn)

        # Аватар пользователя и выпадающее меню
        self._avatar = AvatarWidget("А", size=36, palette=palette, parent=self)
        self._avatar_btn = QPushButton("▾", self)
        self._avatar_btn.setFlat(True)
        self._avatar_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._avatar_btn.setFixedSize(20, 36)
        self._avatar_btn.clicked.connect(self._show_profile_menu)

        layout.addWidget(self._avatar)
        layout.addWidget(self._avatar_btn)

        self.retranslate()
        self.set_palette(palette)

    def set_section(self, nav_key: str) -> None:
        self._section_key = nav_key
        self._crumb_section.setText(self._i18n.t(nav_key))

    def set_user_name(self, name: str) -> None:
        self._avatar.set_name(name)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._avatar.set_palette(palette)
        self._crumb_root.setStyleSheet(f"color: {palette.text_muted}; font-size: 12px;")
        self._crumb_sep.setStyleSheet(f"color: {palette.text_muted}; font-size: 12px;")
        self._crumb_section.setStyleSheet(
            f"color: {palette.text_primary}; font-size: 12px; font-weight: 600;"
        )
        self._search_input.setStyleSheet(
            f"""
            QLineEdit {{
                background: {"rgba(255,255,255,20)" if palette.is_dark else "rgba(255,255,255,205)"};
                border: 1px solid {palette.input_border};
                border-radius: 18px;
                padding: 6px 14px;
                font-size: 12px;
                color: {palette.text_primary};
            }}
            QLineEdit:focus {{
                border: 1.5px solid {palette.accent};
            }}
            """
        )
        self._bell_btn.setStyleSheet(
            f"""
            QPushButton {{
                background: {"rgba(255,255,255,22)" if palette.is_dark else "rgba(255,255,255,215)"};
                border: 1px solid {palette.input_border};
                border-radius: 18px;
                font-size: 14px;
                padding: 0px;
            }}
            QPushButton:hover {{
                border-color: {palette.accent};
            }}
            """
        )
        self._avatar_btn.setStyleSheet(
            f"color: {palette.text_secondary}; background: transparent; border: none; font-size: 12px;"
        )

    def retranslate(self) -> None:
        self._crumb_root.setText(self._i18n.t("breadcrumb_root"))
        self._crumb_section.setText(self._i18n.t(self._section_key))
        self._search_input.setPlaceholderText(
            f"🔍  {self._i18n.t('search_placeholder')}   {self._i18n.t('search_shortcut')}"
        )

    def _show_notifications_menu(self) -> None:
        menu = QMenu(self)
        title_act = QAction(f"✦  {self._i18n.t('notifications_title')}", menu)
        title_act.setEnabled(False)
        menu.addAction(title_act)
        menu.addSeparator()

        a1 = QAction(f"• {self._i18n.t('notifications_daily')}", menu)
        a1.triggered.connect(lambda: self.navigateRequested.emit("home"))
        menu.addAction(a1)

        a2 = QAction(f"• {self._i18n.t('notifications_diary')}", menu)
        a2.triggered.connect(lambda: self.navigateRequested.emit("diary"))
        menu.addAction(a2)

        a3 = QAction(f"• {self._i18n.t('notifications_insight')}", menu)
        a3.triggered.connect(lambda: self.navigateRequested.emit("explore"))
        menu.addAction(a3)

        menu.exec(self._bell_btn.mapToGlobal(self._bell_btn.rect().bottomLeft()))

    def _show_profile_menu(self) -> None:
        menu = QMenu(self)
        p_act = QAction(self._i18n.t("menu_profile"), menu)
        p_act.triggered.connect(lambda: self.navigateRequested.emit("profile"))
        menu.addAction(p_act)

        s_act = QAction(self._i18n.t("menu_settings"), menu)
        s_act.triggered.connect(lambda: self.navigateRequested.emit("settings"))
        menu.addAction(s_act)

        menu.addSeparator()
        out_act = QAction(self._i18n.t("menu_logout"), menu)
        out_act.triggered.connect(self.logoutRequested.emit)
        menu.addAction(out_act)

        menu.exec(self._avatar_btn.mapToGlobal(self._avatar_btn.rect().bottomRight()))
