"""Модуль темы оформления Liquid Glass (светлая, тёмная и системная) и стилей QSS."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

try:
    from PySide6.QtCore import QObject, Qt, Signal
    from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
except ImportError:  # Запасной вариант для запуска тестов без GUI
    class QObject:  # type: ignore[no-redef]
        def __init__(self, parent: Any = None) -> None:
            pass

    class _DummySignal:
        def emit(self, *_args: Any, **_kwargs: Any) -> None:
            pass

        def connect(self, *_args: Any, **_kwargs: Any) -> None:
            pass

    def Signal(*_args: Any, **_kwargs: Any) -> _DummySignal:  # type: ignore[no-redef]
        return _DummySignal()

    Qt = None  # type: ignore[assignment]
    QFont = None  # type: ignore[assignment]
    QFontDatabase = None  # type: ignore[assignment]
    QGuiApplication = None  # type: ignore[assignment]


@dataclass(frozen=True)
class ThemePalette:
    """Палитра цветов Liquid Glass для конкретной темы."""

    name: str
    is_dark: bool
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    bg_base_top: str
    bg_base_bottom: str
    blob_mint: str
    blob_lavender: str
    blob_warm: str
    sidebar_bg: str
    sidebar_border: str
    glass_bg: str
    glass_bg_hover: str
    glass_border: str
    glass_highlight: str
    card_mint_top: str
    card_mint_bottom: str
    card_lavender_top: str
    card_lavender_bottom: str
    card_yellow_top: str
    card_yellow_bottom: str
    card_peach_top: str
    card_peach_bottom: str
    card_sage_top: str
    card_sage_bottom: str
    text_primary: str
    text_secondary: str
    text_muted: str
    input_bg: str
    input_border: str
    input_focus_border: str
    pill_bg: str
    pill_text: str
    danger: str
    shadow_color: str


LIGHT_PALETTE = ThemePalette(
    name="light",
    is_dark=False,
    accent="#3F6B55",
    accent_hover="#335845",
    accent_pressed="#284737",
    accent_soft="#E3EFE6",
    bg_base_top="#F8F6EF",
    bg_base_bottom="#F1EFE6",
    blob_mint="#BFE2C8",
    blob_lavender="#D8CEF2",
    blob_warm="#F4E3BC",
    sidebar_bg="rgba(255, 255, 255, 178)",
    sidebar_border="rgba(255, 255, 255, 210)",
    glass_bg="rgba(255, 255, 255, 172)",
    glass_bg_hover="rgba(255, 255, 255, 205)",
    glass_border="rgba(255, 255, 255, 215)",
    glass_highlight="rgba(255, 255, 255, 125)",
    card_mint_top="rgba(229, 241, 230, 215)",
    card_mint_bottom="rgba(213, 233, 217, 195)",
    card_lavender_top="rgba(235, 229, 248, 215)",
    card_lavender_bottom="rgba(225, 217, 244, 195)",
    card_yellow_top="rgba(250, 241, 216, 220)",
    card_yellow_bottom="rgba(245, 232, 198, 200)",
    card_peach_top="rgba(250, 236, 225, 215)",
    card_peach_bottom="rgba(244, 224, 208, 195)",
    card_sage_top="rgba(235, 243, 234, 215)",
    card_sage_bottom="rgba(223, 236, 223, 195)",
    text_primary="#1E2822",
    text_secondary="#5B665F",
    text_muted="#8A948D",
    input_bg="rgba(255, 255, 255, 215)",
    input_border="rgba(210, 216, 210, 190)",
    input_focus_border="#3F6B55",
    pill_bg="rgba(255, 255, 255, 190)",
    pill_text="#3F6B55",
    danger="#C54B4B",
    shadow_color="rgba(36, 52, 42, 26)",
)

DARK_PALETTE = ThemePalette(
    name="dark",
    is_dark=True,
    accent="#4E8368",
    accent_hover="#5C9779",
    accent_pressed="#3F6B55",
    accent_soft="rgba(63, 107, 85, 75)",
    bg_base_top="#111815",
    bg_base_bottom="#171E1B",
    blob_mint="#1E4634",
    blob_lavender="#2B2444",
    blob_warm="#3A311D",
    sidebar_bg="rgba(24, 32, 28, 175)",
    sidebar_border="rgba(255, 255, 255, 36)",
    glass_bg="rgba(30, 39, 34, 168)",
    glass_bg_hover="rgba(38, 49, 43, 198)",
    glass_border="rgba(255, 255, 255, 42)",
    glass_highlight="rgba(255, 255, 255, 28)",
    card_mint_top="rgba(33, 56, 44, 195)",
    card_mint_bottom="rgba(26, 45, 35, 180)",
    card_lavender_top="rgba(46, 40, 68, 195)",
    card_lavender_bottom="rgba(37, 32, 56, 180)",
    card_yellow_top="rgba(58, 50, 32, 195)",
    card_yellow_bottom="rgba(47, 41, 26, 180)",
    card_peach_top="rgba(58, 42, 36, 195)",
    card_peach_bottom="rgba(46, 33, 29, 180)",
    card_sage_top="rgba(32, 48, 39, 195)",
    card_sage_bottom="rgba(25, 38, 31, 180)",
    text_primary="#EFF4F0",
    text_secondary="#B4C0B8",
    text_muted="#7E8C83",
    input_bg="rgba(22, 29, 25, 210)",
    input_border="rgba(255, 255, 255, 48)",
    input_focus_border="#67A484",
    pill_bg="rgba(42, 54, 47, 200)",
    pill_text="#A9D7BE",
    danger="#E06C6C",
    shadow_color="rgba(0, 0, 0, 95)",
)


def resolve_font_family() -> str:
    """Возвращает Inter, если установлен в системе, иначе системный sans-serif."""
    if QFontDatabase is not None:
        families = set(QFontDatabase.families())
        if "Inter" in families:
            return "Inter"
    return "Sans Serif"


def detect_system_dark() -> bool:
    """Определяет, включена ли тёмная тема в операционной системе."""
    if QGuiApplication is None or Qt is None:
        return False
    try:
        hints = QGuiApplication.styleHints()
        return hints.colorScheme() == Qt.ColorScheme.Dark
    except Exception:
        return False


def detect_system_reduce_motion() -> bool:
    """Проверяет системную настройку уменьшения анимаций (если доступна)."""
    import os

    for env_key in ("QT_REDUCE_MOTION", "PREFERS_REDUCED_MOTION", "AI_COMPASS_REDUCE_MOTION"):
        val = os.environ.get(env_key, "").strip().lower()
        if val in {"1", "true", "yes", "reduce", "on"}:
            return True
    if QGuiApplication is None:
        return False
    try:
        hints = QGuiApplication.styleHints()
        # В некоторых версиях Qt / ОС доступно свойство или метод prefersReducedMotion
        attr = getattr(hints, "prefersReducedMotion", None)
        if callable(attr):
            return bool(attr())
        if isinstance(attr, bool):
            return attr
    except Exception:
        pass
    return False


def get_palette(theme_mode: str) -> ThemePalette:
    """Возвращает объект ThemePalette для режима light, dark или system."""
    if theme_mode == "dark":
        return DARK_PALETTE
    if theme_mode == "system":
        return DARK_PALETTE if detect_system_dark() else LIGHT_PALETTE
    return LIGHT_PALETTE


def build_stylesheet(palette: ThemePalette, font_family: str) -> str:
    """Генерирует глобальный QSS-стиль для элементов управления."""
    return f"""
    * {{
        font-family: "{font_family}", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: {palette.text_primary};
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}

    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 4px 2px 4px 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {"rgba(255,255,255,0.20)" if palette.is_dark else "rgba(63,107,85,0.22)"};
        min-height: 28px;
        border-radius: 4px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {"rgba(255,255,255,0.34)" if palette.is_dark else "rgba(63,107,85,0.40)"};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}

    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDateEdit, QTimeEdit {{
        background: {palette.input_bg};
        border: 1px solid {palette.input_border};
        border-radius: 12px;
        padding: 9px 14px;
        font-size: 13px;
        color: {palette.text_primary};
        selection-background-color: {palette.accent};
        selection-color: #FFFFFF;
    }}

    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QTimeEdit:focus {{
        border: 1.5px solid {palette.input_focus_border};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 28px;
    }}

    QComboBox QAbstractItemView {{
        background: {"#1E2722" if palette.is_dark else "#FFFFFF"};
        border: 1px solid {palette.input_border};
        border-radius: 10px;
        padding: 4px;
        selection-background-color: {palette.accent};
        selection-color: #FFFFFF;
        outline: 0;
    }}

    QPushButton#PrimaryButton {{
        background-color: {palette.accent};
        color: #FFFFFF;
        border: none;
        border-radius: 12px;
        padding: 10px 18px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: {palette.accent_hover};
    }}

    QPushButton#PrimaryButton:pressed {{
        background-color: {palette.accent_pressed};
    }}

    QPushButton#PrimaryButton:disabled {{
        background-color: {"rgba(78, 131, 104, 80)" if palette.is_dark else "rgba(63, 107, 85, 95)"};
        color: rgba(255, 255, 255, 165);
    }}

    QPushButton#GlassButton {{
        background-color: {"rgba(255, 255, 255, 24)" if palette.is_dark else "rgba(255, 255, 255, 210)"};
        color: {palette.text_primary};
        border: 1px solid {palette.input_border};
        border-radius: 12px;
        padding: 9px 16px;
        font-size: 13px;
        font-weight: 500;
    }}

    QPushButton#GlassButton:hover {{
        background-color: {"rgba(255, 255, 255, 38)" if palette.is_dark else "rgba(255, 255, 255, 245)"};
        border-color: {palette.accent};
    }}

    QPushButton#FilterPill {{
        background-color: {"rgba(255, 255, 255, 18)" if palette.is_dark else "rgba(255, 255, 255, 185)"};
        color: {palette.text_secondary};
        border: 1px solid {palette.input_border};
        border-radius: 10px;
        padding: 7px 14px;
        font-size: 12px;
        font-weight: 500;
    }}

    QPushButton#FilterPill:hover {{
        background-color: {"rgba(255, 255, 255, 30)" if palette.is_dark else "rgba(255, 255, 255, 235)"};
        color: {palette.text_primary};
    }}

    QPushButton#FilterPill[active="true"] {{
        background-color: {palette.accent};
        color: #FFFFFF;
        border: 1px solid {palette.accent};
        font-weight: 600;
    }}

    QPushButton#LinkButton {{
        background: transparent;
        border: none;
        color: {palette.accent};
        font-size: 13px;
        font-weight: 600;
        padding: 2px 4px;
        text-align: left;
    }}

    QPushButton#LinkButton:hover {{
        color: {palette.accent_hover};
        text-decoration: underline;
    }}

    QPushButton#DangerButton {{
        background-color: rgba(197, 75, 75, 28);
        color: {palette.danger};
        border: 1px solid rgba(197, 75, 75, 95);
        border-radius: 12px;
        padding: 9px 16px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton#DangerButton:hover {{
        background-color: rgba(197, 75, 75, 48);
    }}

    QCheckBox {{
        spacing: 10px;
        font-size: 12px;
        color: {palette.text_secondary};
    }}

    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 5px;
        border: 1.5px solid {palette.input_border};
        background: {palette.input_bg};
    }}

    QCheckBox::indicator:checked {{
        background: {palette.accent};
        border-color: {palette.accent};
    }}

    QMenu {{
        background: {"#1D2621" if palette.is_dark else "#FFFFFF"};
        border: 1px solid {palette.input_border};
        border-radius: 12px;
        padding: 6px;
    }}

    QMenu::item {{
        padding: 8px 14px;
        border-radius: 8px;
        font-size: 13px;
    }}

    QMenu::item:selected {{
        background: {palette.accent_soft};
        color: {palette.text_primary};
    }}
    """


class ThemeManager(QObject):
    """Менеджер текущей темы (light / dark / system) с живым обновлением."""

    themeChanged = Signal(object)

    def __init__(self, mode: str = "light") -> None:
        super().__init__()
        self._mode = mode if mode in {"light", "dark", "system"} else "light"
        self._font_family = resolve_font_family()
        self._palette = get_palette(self._mode)

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def palette(self) -> ThemePalette:
        return self._palette

    @property
    def font_family(self) -> str:
        return self._font_family

    def set_mode(self, mode: str) -> None:
        if mode not in {"light", "dark", "system"}:
            return
        self._mode = mode
        self._palette = get_palette(mode)
        self.themeChanged.emit(self._palette)

    def refresh_system_theme(self) -> None:
        if self._mode == "system":
            self._palette = get_palette("system")
            self.themeChanged.emit(self._palette)

    def stylesheet(self) -> str:
        return build_stylesheet(self._palette, self._font_family)
