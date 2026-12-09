"""Кнопка бокового меню с векторной иконкой и анимацией активного состояния."""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QEvent,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import QColor, QEnterEvent, QFont, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from theme import ThemePalette
from widgets.glass_card import parse_qcolor
from widgets.motion import NORMAL_MS, reduced_motion


def draw_nav_icon(painter: QPainter, icon_name: str, rect: QRectF, color: QColor) -> None:
    """Рисует минималистичную векторную иконку навигации через QPainter."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(color, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    cx = rect.center().x()
    cy = rect.center().y()
    r = min(rect.width(), rect.height()) * 0.42

    if icon_name == "home":
        path = QPainterPath()
        path.moveTo(cx - r, cy - r * 0.1)
        path.lineTo(cx, cy - r)
        path.lineTo(cx + r, cy - r * 0.1)
        path.lineTo(cx + r * 0.78, cy - r * 0.1)
        path.lineTo(cx + r * 0.78, cy + r * 0.88)
        path.lineTo(cx - r * 0.78, cy + r * 0.88)
        path.lineTo(cx - r * 0.78, cy - r * 0.1)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawRect(QRectF(cx - r * 0.24, cy + r * 0.2, r * 0.48, r * 0.68))

    elif icon_name == "explore":
        painter.drawEllipse(QPointF(cx, cy), r, r)
        diamond = QPainterPath()
        diamond.moveTo(cx + r * 0.42, cy - r * 0.42)
        diamond.lineTo(cx + r * 0.12, cy + r * 0.12)
        diamond.lineTo(cx - r * 0.42, cy + r * 0.42)
        diamond.lineTo(cx - r * 0.12, cy - r * 0.12)
        diamond.closeSubpath()
        painter.drawPath(diamond)

    elif icon_name == "tests":
        box = QRectF(cx - r * 0.78, cy - r * 0.9, r * 1.56, r * 1.8)
        painter.drawRoundedRect(box, 3, 3)
        painter.drawLine(QPointF(cx - r * 0.35, cy - r * 0.32), QPointF(cx + r * 0.42, cy - r * 0.32))
        painter.drawLine(QPointF(cx - r * 0.35, cy + r * 0.08), QPointF(cx + r * 0.42, cy + r * 0.08))
        painter.drawLine(QPointF(cx - r * 0.35, cy + r * 0.48), QPointF(cx + r * 0.2, cy + r * 0.48))

    elif icon_name == "diary":
        painter.drawRoundedRect(QRectF(cx - r * 0.82, cy - r * 0.82, r * 1.64, r * 1.64), 3, 3)
        painter.drawLine(QPointF(cx, cy - r * 0.82), QPointF(cx, cy + r * 0.82))
        painter.drawLine(QPointF(cx - r * 0.52, cy - r * 0.3), QPointF(cx - r * 0.2, cy - r * 0.3))
        painter.drawLine(QPointF(cx - r * 0.52, cy + r * 0.1), QPointF(cx - r * 0.2, cy + r * 0.1))

    elif icon_name == "profile":
        painter.drawEllipse(QPointF(cx, cy - r * 0.38), r * 0.38, r * 0.38)
        arc = QPainterPath()
        arc.moveTo(cx - r * 0.78, cy + r * 0.86)
        arc.quadTo(cx, cy + r * 0.05, cx + r * 0.78, cy + r * 0.86)
        painter.drawPath(arc)

    elif icon_name == "settings":
        painter.drawEllipse(QPointF(cx, cy), r * 0.36, r * 0.36)
        painter.drawEllipse(QPointF(cx, cy), r * 0.78, r * 0.78)
        for angle_i in range(4):
            import math

            ang = angle_i * math.pi / 2.0
            dx = math.cos(ang) * r
            dy = math.sin(ang) * r
            painter.drawLine(QPointF(cx + dx * 0.78, cy + dy * 0.78), QPointF(cx + dx * 1.02, cy + dy * 1.02))

    elif icon_name == "help":
        painter.drawEllipse(QPointF(cx, cy), r * 0.92, r * 0.92)
        f = QFont(painter.font())
        f.setPointSize(9)
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "?")

    painter.restore()


class SidebarButton(QPushButton):
    """Кнопка навигации в боковой панели с плавным включением активного состояния."""

    def __init__(
        self,
        icon_name: str,
        label: str,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(label, parent)
        self._icon_name = icon_name
        self._palette = palette
        self._active = False
        self._hover_val = 0.0
        self._active_progress = 0.0

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(42)
        self.setCheckable(True)

        self._anim = QPropertyAnimation(self, b"hoverVal", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._active_anim = QPropertyAnimation(self, b"activeProgress", self)
        self._active_anim.setDuration(NORMAL_MS)
        self._active_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def get_hover_val(self) -> float:
        return self._hover_val

    def set_hover_val(self, val: float) -> None:
        self._hover_val = val
        self.update()

    hoverVal = Property(float, get_hover_val, set_hover_val)

    def get_active_progress(self) -> float:
        return self._active_progress

    def set_active_progress(self, val: float) -> None:
        val = max(0.0, min(1.0, float(val)))
        if abs(val - self._active_progress) < 0.001:
            return
        self._active_progress = val
        self.update()

    activeProgress = Property(float, get_active_progress, set_active_progress)

    def sizeHint(self) -> QSize:
        return QSize(200, 42)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_active(self, active: bool) -> None:
        self._active = active
        self.setChecked(active)
        target = 1.0 if active else 0.0
        self._active_anim.stop()
        if reduced_motion():
            self.set_active_progress(target)
            return
        self._active_anim.setStartValue(self._active_progress)
        self._active_anim.setEndValue(target)
        self._active_anim.start()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_val)
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_val)
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        active_p = self._active_progress
        hover_p = self._hover_val * (1.0 - active_p)

        if active_p > 0.01:
            bg = parse_qcolor(self._palette.accent_soft)
            bg.setAlpha(int(bg.alpha() * active_p))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, 12, 12)

        if hover_p > 0.01:
            hover_col = (
                QColor(255, 255, 255, int(22 * hover_p))
                if self._palette.is_dark
                else QColor(63, 107, 85, int(20 * hover_p))
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(hover_col)
            painter.drawRoundedRect(rect, 12, 12)

        if active_p > 0.01:
            # Правый акцентный штрих «подрастает» вместе с активацией
            accent = parse_qcolor(self._palette.accent)
            bar_h = 14.0 * active_p
            bar_rect = QRectF(rect.right() - 6, rect.center().y() - bar_h / 2.0, 3.0, bar_h)
            painter.setBrush(accent)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(bar_rect, 1.5, 1.5)

        idle_color = parse_qcolor(self._palette.text_secondary)
        if active_p > 0.01:
            target_color = parse_qcolor("#BBEAD0" if self._palette.is_dark else self._palette.accent)
            text_color = QColor(
                int(idle_color.red() * (1 - active_p) + target_color.red() * active_p),
                int(idle_color.green() * (1 - active_p) + target_color.green() * active_p),
                int(idle_color.blue() * (1 - active_p) + target_color.blue() * active_p),
                int(idle_color.alpha() * (1 - active_p) + target_color.alpha() * active_p),
            )
        else:
            text_color = idle_color

        icon_rect = QRectF(14, (self.height() - 18) / 2, 18, 18)
        draw_nav_icon(painter, self._icon_name, icon_rect, text_color)

        font = QFont(self.font())
        font.setPointSize(13)
        font.setWeight(QFont.Weight.DemiBold if active_p > 0.5 else QFont.Weight.Medium)
        painter.setFont(font)
        painter.setPen(text_color)
        text_rect = QRectF(42, 0, self.width() - 56, self.height())
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        painter.end()
