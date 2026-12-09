"""Векторные иллюстрации, логотип, иконки карточек, аватар и мини-график через QPainter."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QWidget

from theme import ThemePalette
from widgets.compass import CompassWidget
from widgets.glass_card import parse_qcolor

CompassIllustration = CompassWidget


def _draw_four_point_star(painter: QPainter, cx: float, cy: float, r: float, color: QColor) -> None:
    """Рисует четырёхлучевую звезду-искру."""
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


class BrandLogoWidget(QWidget):
    """Иконка бренда AI Compass: тёмно-зелёный скруглённый квадрат со звездой."""

    def __init__(self, size: int = 34, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0, 0, self.width(), self.height())
        grad = QLinearGradient(0, 0, rect.width(), rect.height())
        grad.setColorAt(0.0, QColor("#3F6B55"))
        grad.setColorAt(1.0, QColor("#294B3A"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawRoundedRect(rect, rect.width() * 0.28, rect.height() * 0.28)
        _draw_four_point_star(
            painter,
            rect.center().x(),
            rect.center().y(),
            rect.width() * 0.30,
            QColor("#F7F5EE"),
        )
        painter.end()


class OrbitIllustration(QWidget):
    """Фиолетовая орбита со звёздами для баннера экрана Тесты."""

    def __init__(self, palette: ThemePalette, size: int = 96, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setFixedSize(size, size)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self.width() / 2, self.height() / 2
        r = min(self.width(), self.height()) * 0.36

        bg = QColor("#EAE3FA") if not self._palette.is_dark else QColor(102, 86, 152, 85)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        painter.setPen(QPen(QColor("#8E78C9"), 1.6))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-22)
        painter.drawEllipse(QPointF(0, 0), r * 0.78, r * 0.38)
        painter.rotate(48)
        painter.drawEllipse(QPointF(0, 0), r * 0.78, r * 0.38)
        painter.restore()

        _draw_four_point_star(painter, cx + r * 0.92, cy + r * 0.72, 6.0, QColor("#E3B94E"))
        _draw_four_point_star(painter, cx - r * 0.92, cy - r * 0.65, 4.5, QColor("#8E78C9"))
        painter.end()


class QuestionIllustration(QWidget):
    """Иллюстрация с вопросительным знаком для баннера Помощь."""

    def __init__(self, palette: ThemePalette, size: int = 86, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setFixedSize(size, size)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self.width() / 2, self.height() / 2
        r = min(self.width(), self.height()) * 0.36

        bg = QColor(255, 255, 255, 175) if not self._palette.is_dark else QColor(63, 107, 85, 85)
        border = QColor(255, 255, 255, 230) if not self._palette.is_dark else QColor(255, 255, 255, 45)
        painter.setPen(QPen(border, 1.4))
        painter.setBrush(bg)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        painter.setPen(QPen(parse_qcolor(self._palette.accent), 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r * 0.56, r * 0.56)

        f = QFont(painter.font())
        f.setPointSize(14)
        f.setBold(True)
        painter.setFont(f)
        painter.setPen(parse_qcolor(self._palette.accent))
        painter.drawText(QRectF(cx - r, cy - r, r * 2, r * 2), Qt.AlignmentFlag.AlignCenter, "?")

        _draw_four_point_star(painter, cx + r + 7, cy - r * 0.65, 5.0, QColor("#9C86DC"))
        _draw_four_point_star(painter, cx - r - 6, cy + r * 0.72, 4.5, QColor("#E3B94E"))
        painter.end()


class AvatarWidget(QWidget):
    """Круглый аватар пользователя с инициалами и мягким градиентом."""

    def __init__(
        self,
        name: str = "А",
        size: int = 34,
        palette: ThemePalette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._name = name
        self._palette = palette
        self.setFixedSize(size, size)

    def set_name(self, name: str) -> None:
        self._name = name or "А"
        self.update()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)

        grad = QLinearGradient(0, 0, rect.width(), rect.height())
        grad.setColorAt(0.0, QColor("#53846B"))
        grad.setColorAt(1.0, QColor("#355B48"))
        painter.setPen(QPen(QColor(255, 255, 255, 210), 1.6))
        painter.setBrush(grad)
        painter.drawEllipse(rect)

        initials = "".join(part[0].upper() for part in self._name.split()[:2]) or "А"
        f = QFont(painter.font())
        f.setPointSize(max(10, int(self.width() * 0.34)))
        f.setWeight(QFont.Weight.DemiBold)
        painter.setFont(f)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, initials)
        painter.end()


class SparkChartWidget(QWidget):
    """Мини-график активности дневника (Ты на связи с собой)."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._values = [2, 3, 2, 5, 4, 6, 5]
        self.setFixedHeight(46)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_values(self, values: list[int]) -> None:
        if len(values) >= 2:
            self._values = values
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = max(20.0, float(self.width()) - 8)
        h = max(20.0, float(self.height()) - 8)
        max_v = max(self._values) or 1

        pts: list[QPointF] = []
        n = len(self._values)
        for i, val in enumerate(self._values):
            x = 4.0 + w * (i / max(1, n - 1))
            y = 4.0 + h * (1.0 - (val / max_v) * 0.8)
            pts.append(QPointF(x, y))

        line_path = QPainterPath()
        line_path.moveTo(pts[0])
        for p in pts[1:]:
            line_path.lineTo(p)

        area_path = QPainterPath(line_path)
        area_path.lineTo(pts[-1].x(), self.height())
        area_path.lineTo(pts[0].x(), self.height())
        area_path.closeSubpath()

        accent = parse_qcolor(self._palette.accent)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 68))
        grad.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 5))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawPath(area_path)

        painter.setPen(QPen(accent, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(line_path)
        painter.end()


class IconBadge(QWidget):
    """Цветной квадратный бейдж с векторной иконкой для карточек интересов, тестов и помощи."""

    COLOR_MAP_LIGHT = {
        "mint": ("#DFF0E3", "#366950"),
        "yellow": ("#FAF0CE", "#B0851F"),
        "teal": ("#DCF0F0", "#2C7373"),
        "lavender": ("#EAE3FA", "#6C52AE"),
        "indigo": ("#E3E7FA", "#4A5AB2"),
        "peach": ("#FBE8DC", "#BE6439"),
        "purple": ("#EFE3FA", "#7F4CB0"),
    }

    COLOR_MAP_DARK = {
        "mint": ("rgba(63,107,85,90)", "#A4DFBE"),
        "yellow": ("rgba(155,124,42,90)", "#F2D57E"),
        "teal": ("rgba(44,115,115,90)", "#95D8D8"),
        "lavender": ("rgba(108,82,174,90)", "#C9B7FA"),
        "indigo": ("rgba(74,90,178,90)", "#B1BDF9"),
        "peach": ("rgba(176,100,57,90)", "#F5BA98"),
        "purple": ("rgba(127,76,176,90)", "#D6B2F7"),
    }

    def __init__(
        self,
        icon_key: str,
        tone: str,
        palette: ThemePalette,
        size: int = 38,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._icon_key = icon_key
        self._tone = tone
        self._palette = palette
        self.setFixedSize(size, size)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_icon(self, icon_key: str, tone: str) -> None:
        self._icon_key = icon_key
        self._tone = tone
        self.update()

    def accent_hex(self) -> str:
        cmap = self.COLOR_MAP_DARK if self._palette.is_dark else self.COLOR_MAP_LIGHT
        return cmap.get(self._tone, cmap["mint"])[1]

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cmap = self.COLOR_MAP_DARK if self._palette.is_dark else self.COLOR_MAP_LIGHT
        bg_str, fg_str = cmap.get(self._tone, cmap["mint"])

        rect = QRectF(0, 0, self.width(), self.height())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(parse_qcolor(bg_str))
        painter.drawRoundedRect(rect, 11, 11)

        fg = QColor(fg_str)
        painter.setPen(QPen(fg, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        cx, cy = rect.center().x(), rect.center().y()
        r = rect.width() * 0.25
        k = self._icon_key

        if k == "globe":
            painter.drawEllipse(QPointF(cx, cy), r, r)
            painter.drawEllipse(QPointF(cx, cy), r * 0.45, r)
            painter.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))
        elif k == "map":
            path = QPainterPath()
            path.moveTo(cx - r, cy - r * 0.7)
            path.lineTo(cx - r * 0.3, cy - r * 0.9)
            path.lineTo(cx + r * 0.3, cy - r * 0.65)
            path.lineTo(cx + r, cy - r * 0.85)
            path.lineTo(cx + r, cy + r * 0.7)
            path.lineTo(cx + r * 0.3, cy + r * 0.9)
            path.lineTo(cx - r * 0.3, cy + r * 0.65)
            path.lineTo(cx - r, cy + r * 0.85)
            path.closeSubpath()
            painter.drawPath(path)
            painter.drawLine(QPointF(cx - r * 0.3, cy - r * 0.9), QPointF(cx - r * 0.3, cy + r * 0.65))
            painter.drawLine(QPointF(cx + r * 0.3, cy - r * 0.65), QPointF(cx + r * 0.3, cy + r * 0.9))
        elif k == "car":
            painter.drawRoundedRect(QRectF(cx - r, cy - r * 0.2, r * 2, r * 0.75), 3, 3)
            roof = QPainterPath()
            roof.moveTo(cx - r * 0.7, cy - r * 0.2)
            roof.lineTo(cx - r * 0.45, cy - r * 0.75)
            roof.lineTo(cx + r * 0.45, cy - r * 0.75)
            roof.lineTo(cx + r * 0.7, cy - r * 0.2)
            painter.drawPath(roof)
            painter.drawEllipse(QPointF(cx - r * 0.55, cy + r * 0.6), r * 0.22, r * 0.22)
            painter.drawEllipse(QPointF(cx + r * 0.55, cy + r * 0.6), r * 0.22, r * 0.22)
        elif k == "shirt":
            shirt = QPainterPath()
            shirt.moveTo(cx - r * 0.45, cy - r * 0.85)
            shirt.lineTo(cx - r, cy - r * 0.45)
            shirt.lineTo(cx - r * 0.65, cy - r * 0.05)
            shirt.lineTo(cx - r * 0.65, cy + r * 0.85)
            shirt.lineTo(cx + r * 0.65, cy + r * 0.85)
            shirt.lineTo(cx + r * 0.65, cy - r * 0.05)
            shirt.lineTo(cx + r, cy - r * 0.45)
            shirt.lineTo(cx + r * 0.45, cy - r * 0.85)
            shirt.quadTo(cx, cy - r * 0.55, cx - r * 0.45, cy - r * 0.85)
            painter.drawPath(shirt)
        elif k == "book":
            painter.drawRoundedRect(QRectF(cx - r * 0.95, cy - r * 0.75, r * 1.9, r * 1.5), 2.5, 2.5)
            painter.drawLine(QPointF(cx, cy - r * 0.75), QPointF(cx, cy + r * 0.75))
        elif k == "camera":
            painter.drawRoundedRect(QRectF(cx - r, cy - r * 0.6, r * 2, r * 1.35), 3, 3)
            painter.drawEllipse(QPointF(cx, cy + r * 0.08), r * 0.4, r * 0.4)
            painter.drawLine(QPointF(cx - r * 0.35, cy - r * 0.85), QPointF(cx + r * 0.35, cy - r * 0.85))
        elif k == "lightning":
            bolt = QPainterPath()
            bolt.moveTo(cx + r * 0.15, cy - r)
            bolt.lineTo(cx - r * 0.6, cy + r * 0.1)
            bolt.lineTo(cx + r * 0.05, cy + r * 0.1)
            bolt.lineTo(cx - r * 0.15, cy + r)
            bolt.lineTo(cx + r * 0.6, cy - r * 0.1)
            bolt.lineTo(cx - r * 0.05, cy - r * 0.1)
            bolt.closeSubpath()
            painter.drawPath(bolt)
        elif k == "heart":
            hp = QPainterPath()
            hp.moveTo(cx, cy + r * 0.85)
            hp.cubicTo(cx - r * 1.3, cy + r * 0.1, cx - r * 0.9, cy - r * 0.95, cx, cy - r * 0.35)
            hp.cubicTo(cx + r * 0.9, cy - r * 0.95, cx + r * 1.3, cy + r * 0.1, cx, cy + r * 0.85)
            painter.drawPath(hp)
        elif k == "cap":
            cap = QPainterPath()
            cap.moveTo(cx, cy - r * 0.75)
            cap.lineTo(cx + r, cy - r * 0.2)
            cap.lineTo(cx, cy + r * 0.3)
            cap.lineTo(cx - r, cy - r * 0.2)
            cap.closeSubpath()
            painter.drawPath(cap)
            painter.drawLine(QPointF(cx - r * 0.55, cy + r * 0.08), QPointF(cx - r * 0.55, cy + r * 0.68))
            painter.drawLine(QPointF(cx + r * 0.55, cy + r * 0.08), QPointF(cx + r * 0.55, cy + r * 0.68))
            painter.drawLine(QPointF(cx - r * 0.55, cy + r * 0.68), QPointF(cx + r * 0.55, cy + r * 0.68))
        elif k == "rocket":
            painter.drawEllipse(QPointF(cx, cy - r * 0.1), r * 0.45, r * 0.82)
            painter.drawLine(QPointF(cx - r * 0.45, cy + r * 0.4), QPointF(cx - r * 0.85, cy + r * 0.8))
            painter.drawLine(QPointF(cx + r * 0.45, cy + r * 0.4), QPointF(cx + r * 0.85, cy + r * 0.8))
        elif k in {"shield", "lock"}:
            sh = QPainterPath()
            sh.moveTo(cx, cy - r * 0.9)
            sh.lineTo(cx + r * 0.8, cy - r * 0.5)
            sh.lineTo(cx + r * 0.65, cy + r * 0.35)
            sh.lineTo(cx, cy + r * 0.95)
            sh.lineTo(cx - r * 0.65, cy + r * 0.35)
            sh.lineTo(cx - r * 0.8, cy - r * 0.5)
            sh.closeSubpath()
            painter.drawPath(sh)
        else:
            _draw_four_point_star(painter, cx, cy, r * 0.85, fg)

        painter.end()
