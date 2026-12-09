"""Фон окна в стиле Liquid Glass: градиент, мягкие цветовые пятна и свет.

Важно про производительность: фон рисуется один раз в уменьшенном
разрешении и растягивается на всё окно. Раньше здесь использовался
QGraphicsBlurEffect (радиус 34 px) поверх полноразмерного QPixmap —
он пересчитывался на каждый resize и был главной причиной подвисаний
при изменении размера окна. Пятна и так являются плавными радиальными
градиентами, поэтому размытие не нужно: уменьшенный кэш даёт ту же
мягкость бесплатно.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPaintEvent,
    QPixmap,
    QRadialGradient,
    QResizeEvent,
)
from PySide6.QtWidgets import QWidget

from theme import ThemePalette

# Кэш фона рисуется не крупнее этого значения по длинной стороне.
_MAX_CACHE_EDGE = 960
_MIN_SCALE = 0.35
# Небольшая задержка, чтобы не перерисовывать фон на каждый шаг ресайза.
_RESIZE_DEBOUNCE_MS = 60


def _parse_color(value: str) -> QColor:
    """Преобразует hex или rgba(...) строку в QColor."""
    value = value.strip()
    if value.startswith("rgba(") and value.endswith(")"):
        parts = [p.strip() for p in value[5:-1].split(",")]
        if len(parts) == 4:
            r, g, b, a = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
            return QColor(r, g, b, a)
    return QColor(value)


class GlassBackdrop(QWidget):
    """Корневой контейнер окна: градиентный фон и «стеклянная» копия для карточек."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._pixmap = QPixmap()
        self._scale = 1.0

        self._rebuild_timer = QTimer(self)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.setInterval(_RESIZE_DEBOUNCE_MS)
        self._rebuild_timer.timeout.connect(self._rebuild_caches)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._rebuild_caches()
        self.update()
        # Просим дочерние карточки перерисоваться с новой палитрой
        for child in self.findChildren(QWidget):
            if hasattr(child, "set_palette") and child is not self:
                child.set_palette(palette)  # type: ignore[attr-defined]

    def blurred_pixmap(self) -> QPixmap:
        """Уменьшенная копия фона: карточки берут из неё «стеклянный» срез."""
        if self._pixmap.isNull() and not self.size().isEmpty():
            self._rebuild_caches()
        return self._pixmap

    def pixmap_scale(self) -> float:
        """Отношение размера кэша фона к размеру виджета (для пересчёта координат)."""
        return self._scale

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._pixmap.isNull():
            self._rebuild_caches()
        else:
            # Пока таймер ждёт, старая копия просто растягивается — это дёшево.
            self._rebuild_timer.start()

    def _paint_blobs(self, painter: QPainter, width: int, height: int) -> None:
        w = max(1, width)
        h = max(1, height)

        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0.0, _parse_color(self._palette.bg_base_top))
        grad.setColorAt(1.0, _parse_color(self._palette.bg_base_bottom))
        painter.fillRect(0, 0, w, h, grad)

        # Мягкие цветные пятна (радиальные градиенты)
        blobs = [
            (QPointF(w * 0.22, h * 0.18), max(w, h) * 0.44, _parse_color(self._palette.blob_mint), 125),
            (QPointF(w * 0.82, h * 0.22), max(w, h) * 0.40, _parse_color(self._palette.blob_lavender), 120),
            (QPointF(w * 0.55, h * 0.86), max(w, h) * 0.45, _parse_color(self._palette.blob_warm), 115),
            (QPointF(w * 0.10, h * 0.85), max(w, h) * 0.34, _parse_color(self._palette.blob_mint), 95),
        ]
        for center, radius, base_color, alpha in blobs:
            c_start = QColor(base_color.red(), base_color.green(), base_color.blue(), alpha)
            c_mid = QColor(base_color.red(), base_color.green(), base_color.blue(), alpha // 3)
            c_end = QColor(base_color.red(), base_color.green(), base_color.blue(), 0)
            radial = QRadialGradient(center, radius)
            radial.setColorAt(0.0, c_start)
            radial.setColorAt(0.55, c_mid)
            radial.setColorAt(1.0, c_end)
            painter.setBrush(radial)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(center, radius, radius)

        # Верхний свет и нижнее затемнение — добавляют фону объём
        if self._palette.is_dark:
            light_top, light_bottom = 14, 0
            shade_top, shade_bottom = 0, 60
        else:
            light_top, light_bottom = 40, 0
            shade_top, shade_bottom = 0, 14

        top_light = QLinearGradient(0, 0, 0, h * 0.55)
        top_light.setColorAt(0.0, QColor(255, 255, 255, light_top))
        top_light.setColorAt(1.0, QColor(255, 255, 255, light_bottom))
        painter.fillRect(0, 0, w, int(h * 0.55), top_light)

        bottom_shade = QLinearGradient(0, h * 0.55, 0, h)
        bottom_shade.setColorAt(0.0, QColor(0, 0, 0, shade_top))
        bottom_shade.setColorAt(1.0, QColor(0, 0, 0, shade_bottom))
        painter.fillRect(0, int(h * 0.55), w, h - int(h * 0.55), bottom_shade)

    def _rebuild_caches(self) -> None:
        self._rebuild_timer.stop()
        size = self.size()
        if size.width() <= 0 or size.height() <= 0:
            return

        longest = max(size.width(), size.height())
        scale = max(_MIN_SCALE, min(1.0, _MAX_CACHE_EDGE / float(longest)))
        cache = QSize(max(1, int(size.width() * scale)), max(1, int(size.height() * scale)))

        pixmap = QPixmap(cache)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._paint_blobs(painter, cache.width(), cache.height())
        painter.end()

        self._pixmap = pixmap
        self._scale = cache.width() / float(size.width())

    def paintEvent(self, _event: QPaintEvent) -> None:
        if self._pixmap.isNull():
            self._rebuild_caches()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if not self._pixmap.isNull():
            painter.drawPixmap(self.rect(), self._pixmap)
        painter.end()
