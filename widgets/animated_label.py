"""QLabel с плавным «докручиванием» числа до нового значения."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation
from PySide6.QtWidgets import QLabel, QWidget

from widgets.motion import reduced_motion


class CountUpLabel(QLabel):
    """Метрика, которая плавно пересчитывается от старого значения к новому."""

    def __init__(self, text: str = "0", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._value = float(text) if str(text).isdigit() else 0.0
        self._target = int(self._value)
        self._anim = QPropertyAnimation(self, b"animatedValue", self)
        self._anim.setDuration(560)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_animated_value(self) -> float:
        return self._value

    def _set_animated_value(self, value: float) -> None:
        self._value = float(value)
        self.setText(str(int(round(self._value))))

    animatedValue = Property(float, _get_animated_value, _set_animated_value)

    def value(self) -> int:
        return self._target

    def set_value(self, value: int, animate: bool = True) -> None:
        target = max(0, int(value))
        if target == self._target:
            return
        self._target = target
        if not animate or reduced_motion() or not self.isVisible():
            self._anim.stop()
            self._set_animated_value(float(target))
            return
        self._anim.stop()
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(float(target))
        self._anim.start()
