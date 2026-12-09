"""Общие настройки движения: длительности и единый флаг reduce-motion.

Модуль намеренно не зависит от Qt-виджетов, чтобы его можно было
использовать и в тестах без графического окружения.
"""

from __future__ import annotations

FAST_MS = 140
NORMAL_MS = 200
SLOW_MS = 340

_reduced = False


def set_reduced_motion(reduced: bool) -> None:
    """Включает или выключает упрощённый режим (без анимаций)."""
    global _reduced
    _reduced = bool(reduced)


def reduced_motion() -> bool:
    """Возвращает True, если анимации должны быть отключены."""
    return _reduced


def duration(ms: int) -> int:
    """Длительность анимации с учётом reduce-motion."""
    return 0 if _reduced else int(ms)
