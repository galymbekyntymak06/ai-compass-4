"""Переключатель Toggle и сегментированный контрол в стиле Liquid Glass."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QPushButton, QWidget

from theme import ThemePalette
from widgets.glass_card import parse_qcolor


class GlassToggle(QAbstractButton):
    """Плавный анимированный тумблер-переключатель."""

    def __init__(self, palette: ThemePalette, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(46, 26)
        self._offset = 1.0 if checked else 0.0

        self._anim = QPropertyAnimation(self, b"thumbOffset", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._on_toggled)

    def get_thumb_offset(self) -> float:
        return self._offset

    def set_thumb_offset(self, val: float) -> None:
        self._offset = val
        self.update()

    thumbOffset = Property(float, get_thumb_offset, set_thumb_offset)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        self._offset = 1.0 if checked else 0.0
        self.update()

    def _on_toggled(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def sizeHint(self) -> QSize:
        return QSize(46, 26)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        on_col = parse_qcolor(self._palette.accent)
        off_col = QColor(255, 255, 255, 38) if self._palette.is_dark else QColor(208, 214, 210, 220)

        t = self._offset
        bg = QColor(
            int(off_col.red() * (1 - t) + on_col.red() * t),
            int(off_col.green() * (1 - t) + on_col.green() * t),
            int(off_col.blue() * (1 - t) + on_col.blue() * t),
            int(off_col.alpha() * (1 - t) + on_col.alpha() * t),
        )

        rect = QRectF(0, 0, self.width(), self.height())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, 13, 13)

        thumb_d = 20.0
        x = 3.0 + (self.width() - thumb_d - 6.0) * t
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(x, 3.0, thumb_d, thumb_d))
        painter.end()


class SegmentedControl(QWidget):
    """Сегментированный переключатель с плавным перетеканием выделения."""

    selectionChanged = Signal(str)

    def __init__(
        self,
        palette: ThemePalette,
        options: list[tuple[str, str]],
        selected_key: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._options = options
        self._selected = selected_key or (options[0][0] if options else "")
        self._buttons: dict[str, QPushButton] = {}
        self.setFixedHeight(40)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        for key, label in options:
            btn = QPushButton(label, self)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setCheckable(True)
            btn.setChecked(key == self._selected)
            btn.clicked.connect(lambda _chk=False, k=key: self.set_selected(k, emit=True))
            self._buttons[key] = btn
            layout.addWidget(btn, 1)

        self._apply_style()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._apply_style()
        self.update()

    def set_labels(self, options: list[tuple[str, str]]) -> None:
        self._options = options
        for key, label in options:
            if key in self._buttons:
                self._buttons[key].setText(label)

    def selected(self) -> str:
        return self._selected

    def set_selected(self, key: str, emit: bool = False) -> None:
        if key not in self._buttons:
            return
        changed = key != self._selected
        self._selected = key
        for k, btn in self._buttons.items():
            btn.setChecked(k == key)
        self._apply_style()
        if emit and changed:
            self.selectionChanged.emit(key)

    def _apply_style(self) -> None:
        dark = self._palette.is_dark
        active_bg = "rgba(63, 107, 85, 190)" if dark else "#FFFFFF"
        active_fg = "#FFFFFF" if dark else self._palette.text_primary
        idle_fg = self._palette.text_secondary
        for key, btn in self._buttons.items():
            if key == self._selected:
                btn.setStyleSheet(
                    f"""
                    QPushButton {{
                        background-color: {active_bg};
                        color: {active_fg};
                        border: none;
                        border-radius: 10px;
                        padding: 6px 12px;
                        font-size: 12px;
                        font-weight: 600;
                    }}
                    """
                )
            else:
                btn.setStyleSheet(
                    f"""
                    QPushButton {{
                        background-color: transparent;
                        color: {idle_fg};
                        border: none;
                        border-radius: 10px;
                        padding: 6px 12px;
                        font-size: 12px;
                        font-weight: 500;
                    }}
                    QPushButton:hover {{
                        color: {self._palette.text_primary};
                    }}
                    """
                )

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bg = QColor(255, 255, 255, 18) if self._palette.is_dark else QColor(225, 230, 224, 150)
        border = QColor(255, 255, 255, 32) if self._palette.is_dark else QColor(210, 218, 212, 180)
        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 13, 13)
        painter.end()
