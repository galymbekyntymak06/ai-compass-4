"""Стеклянные карточки и бейджи в стиле Liquid Glass.

Производительность: раньше каждая карточка несла QGraphicsDropShadowEffect,
у которого на каждом кадре анимации наведения менялись blurRadius и offset.
Это заставляло Qt заново рендерить и размывать карточку 60 раз в секунду
(а при прокрутке — для всех карточек сразу). Теперь глубина рисуется прямо
в paintEvent: внутренняя тень-градиент, верхний блик, акцентное свечение
на наведении. Никаких QGraphicsEffect — прокрутка и hover идут без лагов.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QEvent,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QEnterEvent,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from theme import ThemePalette
from widgets.motion import FAST_MS, NORMAL_MS, reduced_motion


@lru_cache(maxsize=256)
def _rgba(value: str) -> tuple[int, int, int, int]:
    """Разбирает строку цвета в кортеж RGBA (кэшируется: цветов немного)."""
    v = value.strip()
    if v.startswith("rgba(") and v.endswith(")"):
        parts = [p.strip() for p in v[5:-1].split(",")]
        if len(parts) == 4:
            return int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
    color = QColor(v)
    return color.red(), color.green(), color.blue(), color.alpha()


def parse_qcolor(value: str) -> QColor:
    """Преобразует строку цвета rgba(...) или #hex в QColor."""
    r, g, b, a = _rgba(value)
    return QColor(r, g, b, a)


class GlassCard(QFrame):
    """Карточка Liquid Glass с бликом, глубиной и плавной анимацией наведения."""

    def __init__(
        self,
        palette: ThemePalette,
        variant: str = "default",
        radius: int = 22,
        hoverable: bool = True,
        with_shadow: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._variant = variant
        self._radius = radius
        self._hoverable = hoverable
        self._depth = with_shadow
        self._reduced_motion = False
        self._hover_progress = 0.0
        self._press_progress = 0.0
        self._backdrop_ref: QWidget | None = None

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.Shape.NoFrame)

        self._hover_anim = QPropertyAnimation(self, b"hoverProgress", self)
        self._hover_anim.setDuration(NORMAL_MS)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._press_anim = QPropertyAnimation(self, b"pressProgress", self)
        self._press_anim.setDuration(FAST_MS)
        self._press_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    # --- анимируемые свойства ---

    def get_hover_progress(self) -> float:
        return self._hover_progress

    def set_hover_progress(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._hover_progress) < 0.001:
            return
        self._hover_progress = value
        self.update()

    hoverProgress = Property(float, get_hover_progress, set_hover_progress)

    def get_press_progress(self) -> float:
        return self._press_progress

    def set_press_progress(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._press_progress) < 0.001:
            return
        self._press_progress = value
        self.update()

    pressProgress = Property(float, get_press_progress, set_press_progress)

    # --- служебное ---

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = bool(reduced)
        if self._reduced_motion:
            self._hover_anim.stop()
            self._press_anim.stop()
            self.set_press_progress(0.0)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_variant(self, variant: str) -> None:
        self._variant = variant
        self.update()

    def _animate_hover(self, target: float) -> None:
        self._hover_anim.stop()
        if self._reduced_motion or reduced_motion():
            self.set_hover_progress(target)
            return
        self._hover_anim.setStartValue(self._hover_progress)
        self._hover_anim.setEndValue(target)
        self._hover_anim.start()

    def enterEvent(self, event: QEnterEvent) -> None:
        if self._hoverable:
            self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        if self._hoverable:
            self._animate_hover(0.0)
            self._press_anim.stop()
            self.set_press_progress(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if self._hoverable and not (self._reduced_motion or reduced_motion()):
            self._press_anim.stop()
            self._press_anim.setStartValue(self._press_progress)
            self._press_anim.setEndValue(1.0)
            self._press_anim.start()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: Any) -> None:
        if self._hoverable and not (self._reduced_motion or reduced_motion()):
            self._press_anim.stop()
            self._press_anim.setStartValue(self._press_progress)
            self._press_anim.setEndValue(0.0)
            self._press_anim.start()
        super().mouseReleaseEvent(event)

    def _colors_for_variant(self) -> tuple[QColor, QColor]:
        p = self._palette
        mapping = {
            "mint": (p.card_mint_top, p.card_mint_bottom),
            "lavender": (p.card_lavender_top, p.card_lavender_bottom),
            "yellow": (p.card_yellow_top, p.card_yellow_bottom),
            "peach": (p.card_peach_top, p.card_peach_bottom),
            "sage": (p.card_sage_top, p.card_sage_bottom),
            "sidebar": (p.sidebar_bg, p.sidebar_bg),
        }
        top_str, bot_str = mapping.get(self._variant, (p.glass_bg, p.glass_bg))
        top_col = parse_qcolor(top_str)
        bot_col = parse_qcolor(bot_str)
        if self._hover_progress > 0:
            boost = int(26 * self._hover_progress)
            top_col.setAlpha(min(248, top_col.alpha() + boost))
            bot_col.setAlpha(min(240, bot_col.alpha() + boost))
        return top_col, bot_col

    def _find_backdrop(self) -> QWidget | None:
        if self._backdrop_ref is not None:
            return self._backdrop_ref
        curr = self.parentWidget()
        while curr is not None:
            if hasattr(curr, "blurred_pixmap") and hasattr(curr, "pixmap_scale"):
                self._backdrop_ref = curr
                return curr
            curr = curr.parentWidget()
        return None

    def paintEvent(self, _event: QPaintEvent) -> None:
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if rect.width() <= 1 or rect.height() <= 1:
            return

        hover = self._hover_progress
        press = self._press_progress
        dark = self._palette.is_dark

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setClipPath(path)

        # Фон под карточкой (уменьшенная копия фона окна) — эффект матового стекла
        backdrop = self._find_backdrop()
        if backdrop is not None:
            blurred = backdrop.blurred_pixmap()  # type: ignore[attr-defined]
            if not blurred.isNull():
                scale = float(backdrop.pixmap_scale())  # type: ignore[attr-defined]
                origin = self.mapTo(backdrop, QPoint(0, 0))
                painter.drawPixmap(
                    QRectF(0, 0, self.width(), self.height()),
                    blurred,
                    QRectF(
                        origin.x() * scale,
                        origin.y() * scale,
                        self.width() * scale,
                        self.height() * scale,
                    ),
                )

        # Полупрозрачный цветовой слой стекла
        top_col, bot_col = self._colors_for_variant()
        fill_grad = QLinearGradient(0, 0, 0, rect.height())
        fill_grad.setColorAt(0.0, top_col)
        fill_grad.setColorAt(1.0, bot_col)
        painter.fillPath(path, fill_grad)

        # Мягкий блик-градиент сверху для объёма стекла
        hl_col = parse_qcolor(self._palette.glass_highlight)
        hl_end = QColor(hl_col.red(), hl_col.green(), hl_col.blue(), 0)
        hl_height = rect.height() * (0.42 + 0.08 * hover)
        hl_grad = QLinearGradient(0, 0, 0, hl_height)
        hl_grad.setColorAt(0.0, hl_col)
        hl_grad.setColorAt(1.0, hl_end)
        painter.fillPath(path, hl_grad)

        # Диагональный отблеск, который «просыпается» при наведении
        if hover > 0.01:
            sheen = QLinearGradient(rect.width() * 0.05, 0, rect.width() * 0.45, rect.height())
            sheen.setColorAt(0.0, QColor(255, 255, 255, 0))
            sheen.setColorAt(0.5, QColor(255, 255, 255, int(26 * hover)))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillPath(path, sheen)

        # Глубина: мягкая тень снизу внутри карточки (заменяет drop shadow)
        if self._depth:
            depth = QLinearGradient(0, rect.height() * 0.52, 0, rect.height())
            depth.setColorAt(0.0, QColor(0, 0, 0, 0))
            depth.setColorAt(
                1.0,
                QColor(0, 0, 0, int((34 if dark else 14) + 8 * hover)),
            )
            painter.fillPath(path, depth)

        # Нажатие: лёгкое затемнение
        if press > 0.01:
            painter.fillPath(path, QColor(0, 0, 0, int(18 * press)))

        # Акцентное свечение по контуру при наведении
        if hover > 0.01 and self._hoverable:
            accent = parse_qcolor(self._palette.accent)
            glow = QColor(accent.red(), accent.green(), accent.blue(), int(46 * hover))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(glow, 2.0))
            painter.drawPath(path)

        painter.setClipping(False)

        # Тонкая светлая обводка 1 px
        border_col = parse_qcolor(
            self._palette.sidebar_border if self._variant == "sidebar" else self._palette.glass_border
        )
        if hover > 0 and self._hoverable:
            accent = parse_qcolor(self._palette.accent)
            border_col = QColor(
                int(border_col.red() * (1 - 0.35 * hover) + accent.red() * 0.35 * hover),
                int(border_col.green() * (1 - 0.35 * hover) + accent.green() * 0.35 * hover),
                int(border_col.blue() * (1 - 0.35 * hover) + accent.blue() * 0.35 * hover),
                min(255, border_col.alpha() + 20),
            )
        painter.setPen(QPen(border_col, 1.0))
        painter.drawPath(path)
        painter.end()


class PillBadge(QLabel):
    """Аккуратный скруглённый бейдж для статусов и тегов."""

    def __init__(
        self,
        text: str,
        palette: ThemePalette,
        tone: str = "neutral",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._palette = palette
        self._tone = tone
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._apply_style()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._apply_style()

    def set_tone(self, tone: str) -> None:
        self._tone = tone
        self._apply_style()

    def _apply_style(self) -> None:
        dark = self._palette.is_dark
        tones = {
            "neutral": ("rgba(255,255,255,24)" if dark else "rgba(255,255,255,215)", self._palette.text_secondary),
            "mint": ("rgba(63,107,85,80)" if dark else "#DFF0E3", "#B9E5C9" if dark else "#2F5E46"),
            "lavender": ("rgba(116,96,176,75)" if dark else "#EAE3FA", "#D6C9FA" if dark else "#5C4799"),
            "yellow": ("rgba(168,136,54,75)" if dark else "#F9EECC", "#F3DC96" if dark else "#7A5E1B"),
            "peach": ("rgba(176,108,74,75)" if dark else "#FCE9DC", "#F5C4A8" if dark else "#934D2A"),
            "teal": ("rgba(56,128,128,75)" if dark else "#DDF1F1", "#A8E2E2" if dark else "#276464"),
        }
        bg, fg = tones.get(self._tone, tones["neutral"])
        border = "rgba(255,255,255,34)" if dark else "rgba(255,255,255,230)"
        self.setStyleSheet(
            f"""
            QLabel {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {border};
                border-radius: 10px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }}
            """
        )


class EmptyStateCard(GlassCard):
    """Дружелюбное пустое состояние с кратким пояснением и одной целевой кнопкой."""

    actionClicked = Signal()

    def __init__(
        self,
        title: str,
        subtitle: str,
        button_text: str,
        palette: ThemePalette,
        icon_glyph: str = "✦",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(palette, variant="default", radius=22, hoverable=False, parent=parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 30, 28, 30)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._glyph_lbl = QLabel(icon_glyph, self)
        self._glyph_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_lbl = QLabel(title, self)
        self._title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_lbl.setWordWrap(True)
        self._sub_lbl = QLabel(subtitle, self)
        self._sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._sub_lbl.setWordWrap(True)
        self._sub_lbl.setMaximumWidth(440)

        self._action_btn = QPushButton(button_text, self)
        self._action_btn.setObjectName("PrimaryButton")
        self._action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._action_btn.clicked.connect(self.actionClicked.emit)

        layout.addWidget(self._glyph_lbl)
        layout.addWidget(self._title_lbl)
        layout.addWidget(self._sub_lbl)
        layout.addSpacing(4)
        layout.addWidget(self._action_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.set_palette(palette)

    def set_content(self, title: str, subtitle: str, button_text: str) -> None:
        self._title_lbl.setText(title)
        self._sub_lbl.setText(subtitle)
        self._action_btn.setText(button_text)

    def set_palette(self, palette: ThemePalette) -> None:
        super().set_palette(palette)
        self._glyph_lbl.setStyleSheet(f"font-size: 26px; color: {palette.accent};")
        self._title_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {palette.text_primary};")
        self._sub_lbl.setStyleSheet(f"font-size: 13px; color: {palette.text_secondary};")
