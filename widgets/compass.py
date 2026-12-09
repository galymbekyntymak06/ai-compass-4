"""Виджет компаса CompassWidget с плавным поворотом стрелки через QPropertyAnimation к активному фокусу."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QHideEvent, QPainter, QPainterPath, QPaintEvent, QPen, QPolygonF, QShowEvent
from PySide6.QtWidgets import QWidget

from compass_planner import compute_compass_angle
from theme import ThemePalette
from widgets.glass_card import parse_qcolor


def _draw_spark(painter: QPainter, cx: float, cy: float, r: float, color: QColor) -> None:
    """Рисует четырёхлучевую звезду-искру вокруг циферблата."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    path = QPainterPath()
    inner = r * 0.34
    pts = [
        QPointF(cx, cy - r),
        QPointF(cx + inner, cy - inner),
        QPointF(cx + r, cy),
        QPointF(cx + inner, cy + inner),
        QPointF(cx, cy + r),
        QPointF(cx - inner, cy + inner),
        QPointF(cx - r, cy),
        QPointF(cx - inner, cy - inner),
    ]
    path.moveTo(pts[0])
    for p in pts[1:]:
        path.lineTo(p)
    path.closeSubpath()
    painter.drawPath(path)
    painter.restore()


class CompassWidget(QWidget):
    """Интерактивный компас AI Compass: плавно направляет стрелку к текущему активному фокусу."""

    DEFAULT_REST_ANGLE = -132.0

    def __init__(self, palette: ThemePalette, size: int = 126, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._needle_angle: float = self.DEFAULT_REST_ANGLE
        self._target_angle: float = self.DEFAULT_REST_ANGLE
        self._active_focus: str = "general"
        self._glow: float = 0.0
        self._reduced_motion: bool = False
        self.setFixedSize(size, size)

        self._angle_anim = QPropertyAnimation(self, b"needleAngle", self)
        self._angle_anim.setDuration(560)
        self._angle_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._glow_anim = QPropertyAnimation(self, b"glowLevel", self)
        self._glow_anim.setDuration(720)
        self._glow_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        # Медленно бегущий пунктир орбиты: дешёвая «живая» деталь (виджет маленький)
        self._orbit_phase = 0.0
        self._orbit_timer = QTimer(self)
        self._orbit_timer.setInterval(90)
        self._orbit_timer.timeout.connect(self._tick_orbit)

    def get_needle_angle(self) -> float:
        return self._needle_angle

    def set_needle_angle(self, angle: float) -> None:
        self._needle_angle = float(angle)
        self.update()

    needleAngle = Property(float, get_needle_angle, set_needle_angle)

    def get_glow_level(self) -> float:
        return self._glow

    def set_glow_level(self, level: float) -> None:
        self._glow = max(0.0, min(1.0, float(level)))
        self.update()

    glowLevel = Property(float, get_glow_level, set_glow_level)

    def active_focus(self) -> str:
        return self._active_focus

    def target_angle(self) -> float:
        return self._target_angle

    def reset_needle(self) -> None:
        """Возвращает стрелку в исходное положение перед очередным входом на главный экран."""
        self._angle_anim.stop()
        self._glow_anim.stop()
        self._needle_angle = self.DEFAULT_REST_ANGLE
        self._target_angle = self.DEFAULT_REST_ANGLE
        self._active_focus = "general"
        self._glow = 0.0
        self.update()

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = bool(reduced)
        if self._reduced_motion:
            self._angle_anim.stop()
            self._glow_anim.stop()
            self._orbit_timer.stop()
            self._needle_angle = self._target_angle
            self._glow = 0.0
            self.update()
        elif self.isVisible():
            self._orbit_timer.start()

    def _tick_orbit(self) -> None:
        self._orbit_phase = (self._orbit_phase + 0.9) % 360.0
        self.update()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not self._reduced_motion:
            self._orbit_timer.start()

    def hideEvent(self, event: QHideEvent) -> None:
        self._orbit_timer.stop()
        super().hideEvent(event)

    def set_active_focus(
        self,
        focus_slug: str,
        interests: list[dict[str, Any]] | None = None,
        *,
        animate: bool = True,
        highlight: bool = True,
    ) -> float:
        """Плавно поворачивает стрелку к переданному активному фокусу и возвращает целевой угол."""
        clean_slug = (focus_slug or "general").strip() or "general"
        self._active_focus = clean_slug
        angle = compute_compass_angle(clean_slug, interests)
        self.set_target_angle(angle, animate=animate, highlight=highlight)
        return angle

    def set_target_angle(
        self,
        angle_deg: float,
        animate: bool = True,
        highlight: bool = False,
    ) -> None:
        """Плавно поворачивает стрелку к целевому углу через QPropertyAnimation (OutCubic)."""
        target = float(angle_deg)
        self._target_angle = target
        if self._reduced_motion or not animate:
            self._angle_anim.stop()
            self._glow_anim.stop()
            self._needle_angle = target
            self._glow = 0.0
            self.update()
            return

        # Выбираем кратчайший путь поворота стрелки
        delta = (target - self._needle_angle + 180.0) % 360.0 - 180.0
        end_angle = self._needle_angle + delta

        self._angle_anim.stop()
        self._angle_anim.setStartValue(self._needle_angle)
        self._angle_anim.setEndValue(end_angle)
        self._angle_anim.start()

        if highlight:
            self._glow_anim.stop()
            self._glow_anim.setStartValue(0.88)
            self._glow_anim.setEndValue(0.0)
            self._glow_anim.start()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.5
        r_outer = min(w, h) * 0.42
        accent = parse_qcolor(self._palette.accent)

        # Мягкое кратковременное свечение при загрузке или смене фокуса
        if self._glow > 0.01:
            glow_col = QColor(accent.red(), accent.green(), accent.blue(), int(95 * self._glow))
            painter.setPen(QPen(glow_col, 4.0 + 3.0 * self._glow))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), r_outer + 5, r_outer + 5)

        # Внешняя пунктирная орбита
        orbit_col = QColor(63, 107, 85, 65) if not self._palette.is_dark else QColor(180, 220, 196, 65)
        orbit_pen = QPen(orbit_col, 1.2, Qt.PenStyle.DashLine)
        orbit_pen.setDashOffset(self._orbit_phase)
        painter.setPen(orbit_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r_outer + 9, r_outer + 9)

        # Полупрозрачный стеклянный корпус циферблата
        circle_bg = QColor(255, 255, 255, 195) if not self._palette.is_dark else QColor(34, 48, 40, 210)
        circle_border = QColor(255, 255, 255, 235) if not self._palette.is_dark else QColor(255, 255, 255, 55)
        painter.setPen(QPen(circle_border, 1.5))
        painter.setBrush(circle_bg)
        painter.drawEllipse(QPointF(cx, cy), r_outer, r_outer)

        # Внутреннее кольцо и деления сторон компаса
        painter.setPen(QPen(orbit_col, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r_outer * 0.72, r_outer * 0.72)

        tick_col = QColor(63, 107, 85, 95) if not self._palette.is_dark else QColor(180, 220, 196, 110)
        painter.setPen(QPen(tick_col, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for deg in (-90.0, 0.0, 90.0, 180.0):
            rad = math.radians(deg)
            tx, ty = math.cos(rad), math.sin(rad)
            painter.drawLine(
                QPointF(cx + tx * (r_outer * 0.76), cy + ty * (r_outer * 0.76)),
                QPointF(cx + tx * (r_outer * 0.89), cy + ty * (r_outer * 0.89)),
            )

        # Метка активного фокуса на шкале циферблата
        target_rad = math.radians(self._target_angle)
        mx = cx + math.cos(target_rad) * (r_outer * 0.84)
        my = cy + math.sin(target_rad) * (r_outer * 0.84)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 190))
        painter.drawEllipse(QPointF(mx, my), 3.2, 3.2)

        # Стрелка компаса (остриё акцента указывает на активный фокус, хвост золотистый)
        angle = math.radians(self._needle_angle)
        ux, uy = math.cos(angle), math.sin(angle)
        px, py = -uy, ux
        tip = r_outer * 0.62
        side = r_outer * 0.16

        north_poly = QPolygonF([
            QPointF(cx + ux * tip, cy + uy * tip),
            QPointF(cx + px * side, cy + py * side),
            QPointF(cx - px * side, cy - py * side),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent)
        painter.drawPolygon(north_poly)

        south_poly = QPolygonF([
            QPointF(cx - ux * tip, cy - uy * tip),
            QPointF(cx + px * side, cy + py * side),
            QPointF(cx - px * side, cy - py * side),
        ])
        painter.setBrush(QColor("#E3C26A"))
        painter.drawPolygon(south_poly)

        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(accent, 1.5))
        painter.drawEllipse(QPointF(cx, cy), 4.0, 4.0)

        # Декоративные искры
        _draw_spark(painter, cx - r_outer - 5, cy - r_outer * 0.45, 5.5, QColor("#A992E2"))
        _draw_spark(painter, cx + r_outer + 6, cy - r_outer * 0.65, 4.5, QColor("#E5B94C"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#E5B94C"))
        painter.drawEllipse(QPointF(cx + r_outer * 0.78, cy + r_outer * 0.82), 3.5, 3.5)
        painter.end()
