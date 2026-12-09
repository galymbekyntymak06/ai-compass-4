"""Прогресс-бар и 4-шаговый индикатор маршрута с плавной анимацией и рисованием QPainter."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QHideEvent, QPainter, QPainterPath, QPaintEvent, QPen, QShowEvent
from PySide6.QtWidgets import QWidget

from theme import ThemePalette
from widgets.glass_card import parse_qcolor
from widgets.motion import reduced_motion


class CompassProgressBar(QWidget):
    """Скруглённый прогресс-бар с плавной анимацией изменения значения."""

    def __init__(
        self,
        palette: ThemePalette,
        color_hex: str | None = None,
        height: int = 6,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._custom_color = color_hex
        self._ratio = 0.0
        self.setFixedHeight(height)

        self._anim = QPropertyAnimation(self, b"ratio", self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def get_ratio(self) -> float:
        return self._ratio

    def set_ratio(self, val: float) -> None:
        self._ratio = max(0.0, min(1.0, val))
        self.update()

    ratio = Property(float, get_ratio, set_ratio)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_color(self, color_hex: str | None) -> None:
        self._custom_color = color_hex
        self.update()

    def set_progress(self, current: int, total: int, animate: bool = True) -> None:
        target = max(0.0, min(1.0, (current / total) if total > 0 else 0.0))
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self._ratio)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self.set_ratio(target)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0, 0, self.width(), self.height())
        radius = self.height() / 2.0

        track_col = QColor(255, 255, 255, 28) if self._palette.is_dark else QColor(63, 107, 85, 28)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_col)
        painter.drawRoundedRect(rect, radius, radius)

        if self._ratio > 0.01:
            fill_col = QColor(self._custom_color) if self._custom_color else parse_qcolor(self._palette.accent)
            fill_w = max(self.height(), rect.width() * self._ratio)
            fill_rect = QRectF(0, 0, min(rect.width(), fill_w), self.height())
            painter.setBrush(fill_col)
            painter.drawRoundedRect(fill_rect, radius, radius)

        painter.end()


class RouteStepper(QWidget):
    """4-шаговый горизонтальный маршрут с изогнутыми линиями (Мой маршрут)."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._current_step = 3
        self._labels = ["Знакомство", "Первые открытия", "Эксперименты", "Мой компас"]
        self.setMinimumHeight(74)

        # Пульсирующее кольцо вокруг текущего шага маршрута
        self._pulse = 0.0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(90)
        self._pulse_timer.timeout.connect(self._tick_pulse)

    def set_reduced_motion(self, reduced: bool) -> None:
        if reduced:
            self._pulse_timer.stop()
            self._pulse = 0.0
            self.update()
        elif self.isVisible():
            self._pulse_timer.start()

    def _tick_pulse(self) -> None:
        self._pulse = (self._pulse + 0.05) % 1.0
        self.update()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not reduced_motion():
            self._pulse_timer.start()

    def hideEvent(self, event: QHideEvent) -> None:
        self._pulse_timer.stop()
        super().hideEvent(event)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_data(self, current_step: int, labels: list[str]) -> None:
        self._current_step = max(1, min(4, current_step))
        if len(labels) == 4:
            self._labels = labels
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = self.width()
        y_center = 24.0
        radius = 15.0
        margin_x = max(56.0, w * 0.11)
        span = max(100.0, w - margin_x * 2)
        xs = [margin_x + span * (i / 3.0) for i in range(4)]

        # Рисуем плавные соединительные кривые между шагами
        for idx in range(3):
            x1, x2 = xs[idx] + radius + 4, xs[idx + 1] - radius - 4
            if x2 <= x1:
                continue
            path = QPainterPath()
            path.moveTo(x1, y_center)
            ctrl_y = y_center + (10.0 if idx % 2 == 0 else -10.0)
            path.quadTo((x1 + x2) / 2.0, ctrl_y, x2, y_center)

            done_segment = (idx + 1) < self._current_step
            if done_segment:
                pen = QPen(parse_qcolor(self._palette.accent), 1.8)
            else:
                muted_line = QColor(255, 255, 255, 45) if self._palette.is_dark else QColor(63, 107, 85, 55)
                pen = QPen(muted_line, 1.5, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

        # Рисуем кружки и подписи
        for idx, x in enumerate(xs):
            step_num = idx + 1
            center = QPointF(x, y_center)
            if step_num < self._current_step:
                # Пройденный шаг — зелёный кружок с галочкой
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(parse_qcolor(self._palette.accent))
                painter.drawEllipse(center, radius, radius)

                check_pen = QPen(QColor("#FFFFFF"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                painter.setPen(check_pen)
                check = QPainterPath()
                check.moveTo(x - 5.5, y_center + 0.5)
                check.lineTo(x - 1.5, y_center + 4.5)
                check.lineTo(x + 5.5, y_center - 4.0)
                painter.drawPath(check)

            elif step_num == self._current_step:
                # Мягкая расходящаяся волна вокруг активного шага
                if not reduced_motion():
                    wave_col = parse_qcolor(self._palette.accent)
                    wave_col.setAlpha(int(46 * (1.0 - self._pulse)))
                    painter.setPen(QPen(wave_col, 1.4))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    wave_r = radius + 3.0 + 7.0 * self._pulse
                    painter.drawEllipse(center, wave_r, wave_r)

                # Текущий активный шаг — мягкий жёлтый кружок, как на скриншоте
                painter.setPen(QPen(QColor("#F3D77D"), 1.5))
                painter.setBrush(QColor("#FCE8A6" if not self._palette.is_dark else "#8E7328"))
                painter.drawEllipse(center, radius, radius)

                f = QFont(painter.font())
                f.setPointSize(11)
                f.setBold(True)
                painter.setFont(f)
                painter.setPen(QColor("#5C430C") if not self._palette.is_dark else QColor("#FFF6D6"))
                painter.drawText(QRectF(x - radius, y_center - radius, radius * 2, radius * 2), Qt.AlignmentFlag.AlignCenter, str(step_num))
            else:
                # Будущий шаг
                fill = QColor(255, 255, 255, 22) if self._palette.is_dark else QColor(232, 236, 233, 210)
                border = QColor(255, 255, 255, 40) if self._palette.is_dark else QColor(210, 218, 212, 200)
                painter.setPen(QPen(border, 1.0))
                painter.setBrush(fill)
                painter.drawEllipse(center, radius, radius)

                f = QFont(painter.font())
                f.setPointSize(11)
                f.setWeight(QFont.Weight.Medium)
                painter.setFont(f)
                painter.setPen(parse_qcolor(self._palette.text_muted))
                painter.drawText(QRectF(x - radius, y_center - radius, radius * 2, radius * 2), Qt.AlignmentFlag.AlignCenter, str(step_num))

            # Подпись шага под кружком
            lf = QFont(painter.font())
            lf.setPointSize(11)
            lf.setWeight(QFont.Weight.DemiBold if step_num == self._current_step else QFont.Weight.Normal)
            painter.setFont(lf)
            painter.setPen(
                parse_qcolor(self._palette.text_primary)
                if step_num <= self._current_step
                else parse_qcolor(self._palette.text_muted)
            )
            label_rect = QRectF(x - 68, y_center + radius + 8, 136, 22)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self._labels[idx])

        painter.end()
