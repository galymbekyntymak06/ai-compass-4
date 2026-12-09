"""Единый append-only журнал активности AI Compass.

Модуль не зависит от Qt и от PostgreSQL напрямую: он работает через
интерфейс `ActivityStore`. В приложении используется `PostgresActivityStore`
(та же база, что и остальные данные), в юнит-тестах — `InMemoryActivityStore`.

Все даты (`localDate`, серии, дневная карта) считаются в локальной часовой
зоне пользователя на момент записи события, а не в UTC. Для тестов зона и
часы инжектируются через конструктор `ActivityService`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import sys
import threading
import uuid
from typing import Any, Callable, Protocol

# Типы событий журнала и то, как они называются в дневной карте (get_day_map).
EVENT_TYPES: tuple[str, ...] = ("research", "test", "diary", "profile")
DAY_MAP_TYPE_KEYS: dict[str, str] = {
    "research": "research",
    "test": "tests",
    "diary": "diary",
    "profile": "profile",
}
# Для этих типов повторное действие в тот же локальный день не добавляет
# новое событие, а «дописывает» существующее (дедупликация сессии).
DEDUPE_TYPES: frozenset[str] = frozenset({"diary", "profile"})

ACTIVITY_SCHEMA_VERSION = 1
DEMO_MONTHS = 12
DEMO_SEED = 20261203


class ActivityError(RuntimeError):
    """Ошибка журнала активности."""


# --- Локальные даты и часовые пояса ---------------------------------------


def local_timezone() -> dt.tzinfo:
    """Локальная зона системы на текущий момент (учитывает текущий DST-сдвиг)."""
    return dt.datetime.now().astimezone().tzinfo or dt.timezone.utc


def local_date_of(moment: dt.datetime, tz: dt.tzinfo | None = None) -> dt.date:
    """Локальная календарная дата для aware-момента времени.

    `moment.astimezone(tz)` — единственный корректный способ учесть DST:
    смещение берётся из базы зон на конкретный момент, а не фиксируется один раз.
    """
    if moment.tzinfo is None:
        raise ActivityError("moment must be timezone-aware")
    return moment.astimezone(tz or local_timezone()).date()


def local_today(tz: dt.tzinfo | None = None, clock: Callable[[], dt.datetime] | None = None) -> dt.date:
    """Сегодняшняя дата в локальной зоне (для тестов можно подменить часы)."""
    now = (clock or (lambda: dt.datetime.now().astimezone()))()
    if now.tzinfo is None:
        now = now.astimezone()
    return local_date_of(now, tz)


def _as_date(value: dt.date | dt.datetime | str | None) -> dt.date | None:
    """Приводит date/datetime/'YYYY-MM-DD' к date."""
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value)[:10])


# --- Хранилище -------------------------------------------------------------


class ActivityStore(Protocol):
    """Минимальный интерфейс хранилища событий (реализация в БД или в памяти)."""

    def append(self, user_id: int, event: dict[str, Any]) -> None: ...

    def find_duplicate(
        self, user_id: int, type_: str, ref_id: str | None, local_date: str
    ) -> dict[str, Any] | None: ...

    def update(
        self,
        user_id: int,
        event_id: str,
        *,
        timestamp: str,
        title: str | None,
        meta: dict[str, Any],
    ) -> None: ...

    def load(
        self,
        user_id: int,
        *,
        from_date: dt.date | None = None,
        to_date: dt.date | None = None,
        type_: str | None = None,
    ) -> list[dict[str, Any]]: ...

    def delete_seeded(self, user_id: int) -> int: ...

    def mark_ref_deleted(self, user_id: int, type_: str, ref_id: str) -> int: ...


class InMemoryActivityStore:
    """Хранилище в памяти: используется в юнит-тестах и dev-инструментах."""

    def __init__(self) -> None:
        self._rows: dict[int, list[dict[str, Any]]] = {}

    def _user_rows(self, user_id: int) -> list[dict[str, Any]]:
        return self._rows.setdefault(int(user_id), [])

    def append(self, user_id: int, event: dict[str, Any]) -> None:
        self._user_rows(user_id).append(dict(event, meta=dict(event.get("meta") or {})))

    def find_duplicate(
        self, user_id: int, type_: str, ref_id: str | None, local_date: str
    ) -> dict[str, Any] | None:
        for row in reversed(self._user_rows(user_id)):
            if (
                row["type"] == type_
                and row.get("refId") == ref_id
                and row["localDate"] == local_date
                and not row.get("deleted", False)
            ):
                return dict(row)
        return None

    def update(
        self,
        user_id: int,
        event_id: str,
        *,
        timestamp: str,
        title: str | None,
        meta: dict[str, Any],
    ) -> None:
        for row in self._user_rows(user_id):
            if row["id"] == event_id:
                row["timestamp"] = timestamp
                if title is not None:
                    row["title"] = title
                row["meta"] = dict(meta)
                return
        raise ActivityError(f"event not found: {event_id}")

    def load(
        self,
        user_id: int,
        *,
        from_date: dt.date | None = None,
        to_date: dt.date | None = None,
        type_: str | None = None,
    ) -> list[dict[str, Any]]:
        rows = []
        for row in self._user_rows(user_id):
            if from_date is not None and row["localDate"] < from_date.isoformat():
                continue
            if to_date is not None and row["localDate"] > to_date.isoformat():
                continue
            if type_ is not None and row["type"] != type_:
                continue
            rows.append(dict(row, meta=dict(row.get("meta") or {})))
        rows.sort(key=lambda r: (r["timestamp"], r["id"]))
        return rows

    def delete_seeded(self, user_id: int) -> int:
        rows = self._user_rows(user_id)
        keep = [r for r in rows if not bool((r.get("meta") or {}).get("seed"))]
        removed = len(rows) - len(keep)
        rows[:] = keep
        return removed

    def mark_ref_deleted(self, user_id: int, type_: str, ref_id: str) -> int:
        touched = 0
        for row in self._user_rows(user_id):
            if row["type"] == type_ and str(row.get("refId")) == str(ref_id):
                row["deleted"] = True
                touched += 1
        return touched


class PostgresActivityStore:
    """Хранилище поверх DatabaseService: переиспользует ту же БД и пул подключений."""

    def __init__(self, db: Any) -> None:
        self._db = db

    def append(self, user_id: int, event: dict[str, Any]) -> None:
        self._db.activity_append(user_id, event)

    def find_duplicate(
        self, user_id: int, type_: str, ref_id: str | None, local_date: str
    ) -> dict[str, Any] | None:
        return self._db.activity_find_duplicate(user_id, type_, ref_id, local_date)

    def update(
        self,
        user_id: int,
        event_id: str,
        *,
        timestamp: str,
        title: str | None,
        meta: dict[str, Any],
    ) -> None:
        self._db.activity_update(user_id, event_id, timestamp, title, meta)

    def load(
        self,
        user_id: int,
        *,
        from_date: dt.date | None = None,
        to_date: dt.date | None = None,
        type_: str | None = None,
    ) -> list[dict[str, Any]]:
        return self._db.activity_list(user_id, from_date, to_date, type_)

    def delete_seeded(self, user_id: int) -> int:
        return int(self._db.activity_delete_seeded(user_id))

    def mark_ref_deleted(self, user_id: int, type_: str, ref_id: str) -> int:
        return int(self._db.activity_mark_ref_deleted(user_id, type_, ref_id))


# --- Сервис -----------------------------------------------------------------


class ActivityService:
    """Единый API журнала активности для одного пользователя.

    Пример:
        activity = ActivityService(PostgresActivityStore(db), user_id)
        activity.log_event("diary", ref_id=entry_id, title="Тихий вечер")
        activity.get_day_map(from_="2026-01-01", to="2026-12-31")
        print(activity.get_streaks())  # {"current": 4, "longest": 11}
    """

    def __init__(
        self,
        store: ActivityStore,
        user_id: int,
        *,
        tz: dt.tzinfo | None = None,
        clock: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self._store = store
        self._user_id = int(user_id)
        self._tz = tz
        self._clock = clock or (lambda: dt.datetime.now().astimezone())
        self._subscribers: list[Callable[[dict[str, Any]], None]] = []
        self._lock = threading.Lock()

    # -- запись --

    def log_event(
        self,
        type_: str,
        *,
        ref_id: str | int | None = None,
        title: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Добавляет событие (или дописывает существующее для diary/profile).

        Дедупликация: одна запись дневника — не больше одного события в день
        (повторный сейв увеличивает `meta.edits`), профиль — не больше одного
        события в день. Research/test добавляются каждым действием.
        """
        if type_ not in EVENT_TYPES:
            raise ActivityError(f"unknown activity type: {type_!r}")

        now = self._clock()
        if now.tzinfo is None:
            now = now.astimezone()
        stamp = now.isoformat(timespec="seconds")
        local_date = local_date_of(now, self._tz).isoformat()
        clean_ref = None if ref_id is None else str(ref_id)
        clean_title = None if title is None else str(title)[:255]
        payload_meta = dict(meta or {})

        existing = None
        if type_ in DEDUPE_TYPES:
            existing = self._store.find_duplicate(self._user_id, type_, clean_ref, local_date)

        if existing is not None:
            merged = dict(existing.get("meta") or {})
            merged.update(payload_meta)
            merged["edits"] = int(merged.get("edits", 1) or 1) + 1
            final_title = clean_title if clean_title is not None else existing.get("title")
            self._store.update(
                self._user_id,
                existing["id"],
                timestamp=stamp,
                title=final_title,
                meta=merged,
            )
            event = dict(
                existing,
                timestamp=stamp,
                title=final_title,
                meta=merged,
                localDate=existing.get("localDate", local_date),
            )
        else:
            event = {
                "id": str(uuid.uuid4()),
                "type": type_,
                "timestamp": stamp,
                "localDate": local_date,
                "refId": clean_ref,
                "title": clean_title,
                "meta": payload_meta,
                "deleted": False,
                "version": ACTIVITY_SCHEMA_VERSION,
            }
            self._store.append(self._user_id, event)

        self._emit(event)
        return event

    def mark_ref_deleted(self, type_: str, ref_id: str | int) -> int:
        """Помечает события удалённого объекта `deleted: true` (не удаляет их)."""
        touched = self._store.mark_ref_deleted(self._user_id, type_, str(ref_id))
        return int(touched)

    # -- чтение --

    def get_events(
        self,
        from_: dt.date | str | None = None,
        to: dt.date | str | None = None,
        type_: str | None = None,
    ) -> list[dict[str, Any]]:
        """События в диапазоне дат включительно (по localDate), по возрастанию времени."""
        if type_ is not None and type_ not in EVENT_TYPES:
            raise ActivityError(f"unknown activity type: {type_!r}")
        return self._store.load(
            self._user_id,
            from_date=_as_date(from_),
            to_date=_as_date(to),
            type_=type_,
        )

    def get_day_map(
        self,
        from_: dt.date | str | None = None,
        to: dt.date | str | None = None,
        type_: str | None = None,
    ) -> dict[str, dict[str, int]]:
        """{'YYYY-MM-DD': {'total', 'research', 'tests', 'diary', 'profile'}}."""
        day_map: dict[str, dict[str, int]] = {}
        for event in self.get_events(from_, to, type_):
            bucket = day_map.setdefault(
                event["localDate"],
                {"total": 0, "research": 0, "tests": 0, "diary": 0, "profile": 0},
            )
            bucket["total"] += 1
            bucket[DAY_MAP_TYPE_KEYS[event["type"]]] += 1
        return day_map

    def get_streaks(self) -> dict[str, int]:
        """Текущая и самая длинная серии дней с активностью.

        «Текущая» не обрывается, пока сегодняшний день не закончился: если сегодня
        событий ещё нет, серия считается от вчера. События с `deleted: true`
        продолжают учитываться — действие в тот день реально было.
        """
        days = sorted({dt.date.fromisoformat(e["localDate"]) for e in self.get_events()})
        if not days:
            return {"current": 0, "longest": 0}

        longest = 1
        run = 1
        for prev, cur in zip(days, days[1:]):
            run = run + 1 if (cur - prev).days == 1 else 1
            longest = max(longest, run)

        today = local_today(self._tz, self._clock)
        day_set = set(days)
        if today in day_set:
            cursor = today
        elif (today - dt.timedelta(days=1)) in day_set:
            cursor = today - dt.timedelta(days=1)
        else:
            return {"current": 0, "longest": longest}

        current = 0
        while cursor in day_set:
            current += 1
            cursor -= dt.timedelta(days=1)
        return {"current": current, "longest": longest}

    # -- подписка --

    def subscribe(self, callback: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        """Подписка на новые/обновлённые события. Возвращает функцию отписки."""
        with self._lock:
            self._subscribers.append(callback)

        def _unsubscribe() -> None:
            with self._lock:
                if callback in self._subscribers:
                    self._subscribers.remove(callback)

        return _unsubscribe

    def _emit(self, event: dict[str, Any]) -> None:
        with self._lock:
            subscribers = list(self._subscribers)
        for callback in subscribers:
            try:
                callback(dict(event))
            except Exception:  # noqa: BLE001 — подписчик не должен ломать запись
                pass

    # -- демо-данные (dev) --

    def seed_demo_data(
        self,
        *,
        months: int = DEMO_MONTHS,
        seed: int = DEMO_SEED,
        today: dt.date | None = None,
    ) -> dict[str, int]:
        """Заполняет ~12 месяцев демо-активности. Старые demo-события заменяются."""
        removed = self._store.delete_seeded(self._user_id)
        days = today or local_today(self._tz, self._clock)
        events = build_demo_events(today=days, tz=self._tz, months=months, seed=seed)
        for event in events:
            self._store.append(
                self._user_id,
                dict(event, id=str(uuid.uuid4())),
            )
        return {"created": len(events), "removed": removed}

    def clear_demo_data(self) -> int:
        """Удаляет только демо-события (meta.seed = true), реальные не трогает."""
        return int(self._store.delete_seeded(self._user_id))

    # -- отладка --

    def debug_lines(self, limit: int = 10) -> list[str]:
        """Текст для dev-консоли: последние N событий + серии."""
        events = self.get_events()
        tail = events[-max(1, int(limit)):]
        lines = [f"Активность: {len(events)} событий, показаны последние {len(tail)}"]
        for event in reversed(tail):
            mark = " (удалён источник)" if event.get("deleted") else ""
            lines.append(
                f"  {event['localDate']}  {event['timestamp'][11:16]}  "
                f"{event['type']:<8} {event.get('title') or ''}{mark}"
            )
        streaks = self.get_streaks()
        lines.append(
            f"Текущая серия: {streaks['current']} дн.; лучшая: {streaks['longest']} дн."
        )
        return lines


# --- Генератор демо-данных ---------------------------------------------------


_DEMO_TITLES: dict[str, tuple[str, ...]] = {
    "research": (
        "Языки и общение",
        "Путешествия",
        "Обучение",
        "Создание контента",
        "Одежда и стиль",
        "Автомобили",
    ),
    "test": (
        "Познай свои интересы",
        "Что даёт тебе энергию?",
        "Какие ценности для тебя важны?",
        "Какой стиль обучения тебе подходит?",
        "Что ты хочешь попробовать?",
        "Что тебе не подходит?",
    ),
    "diary": (
        "Маленькая победа дня",
        "Что дало энергию",
        "Мысль на будущее",
        "Наблюдение за собой",
        "Тихий вечер",
        "Новая идея",
    ),
    "profile": (
        "Профиль обновлён",
        "Новые ответы о себе",
        "Уточнил(а) цель исследования",
        "Обновил(а) дневной ритм",
    ),
}
_TYPE_WEIGHTS: tuple[tuple[str, int], ...] = (
    ("research", 40),
    ("diary", 30),
    ("test", 16),
    ("profile", 8),
)


def _pick_type(rnd: random.Random) -> str:
    total = sum(weight for _, weight in _TYPE_WEIGHTS)
    roll = rnd.uniform(0, total)
    acc = 0.0
    for type_, weight in _TYPE_WEIGHTS:
        acc += weight
        if roll <= acc:
            return type_
    return "research"


def _demo_time_of_day(rnd: random.Random, type_: str) -> dt.time:
    windows = {
        "research": (10, 20),
        "test": (15, 22),
        "diary": (20, 23),
        "profile": (8, 12),
    }
    start_hour, end_hour = windows[type_]
    return dt.time(
        hour=rnd.randint(start_hour, end_hour),
        minute=rnd.randint(0, 59),
    )


def build_demo_events(
    *,
    today: dt.date | None = None,
    tz: dt.tzinfo | None = None,
    months: int = DEMO_MONTHS,
    seed: int = DEMO_SEED,
) -> list[dict[str, Any]]:
    """Строит ~12 месяцев неравномерной активности (чистая функция, без БД).

    Паттерн: серии из 3–10 активных дней, затем перерыв 2–5 дней; на выходных
    событий меньше; ~7 % активных дней — «тяжёлые» (5+ событий); плотность
    событий слегка растёт к последним месяцам.
    """
    rnd = random.Random(seed)
    tz = tz or local_timezone()
    end = today or dt.date.today()
    span_days = max(30, int(months * 30.5))
    start = end - dt.timedelta(days=span_days)

    events: list[dict[str, Any]] = []
    day = start
    index = 0
    while day <= end:
        run_target = rnd.randint(3, 10)
        for _ in range(run_target):
            if day > end:
                break
            progress = (day - start).days / max(1, span_days)
            base_count = 1 + int(round(progress * 1.2))
            count = base_count + (1 if rnd.random() < 0.55 else 0)
            if rnd.random() < 0.5:
                count += 1
            if day.weekday() >= 5:
                count = max(1, count - 1)
                if rnd.random() < 0.35:
                    count = 1
            if rnd.random() < 0.07:
                count = rnd.randint(5, 7)

            day_events: list[dict[str, Any]] = []
            for _ in range(count):
                type_ = _pick_type(rnd)
                moment = dt.datetime.combine(
                    day, _demo_time_of_day(rnd, type_), tzinfo=tz
                )
                meta: dict[str, Any] = {"seed": True}
                if type_ == "test":
                    meta.update(score=rnd.randint(58, 98), duration_min=rnd.randint(4, 9))
                elif type_ == "research":
                    meta.update(phase=rnd.choice(("started", "step", "completed")))
                elif type_ == "diary":
                    meta.update(mood=rnd.choice(("calm", "curiosity", "inspiration", "reflection")))
                elif type_ == "profile":
                    meta.update(fields=rnd.choice((("bio",), ("goal",), ("pace",))))

                index += 1
                day_events.append(
                    {
                        "id": f"seed-{index}",  # перезаписывается uuid при записи
                        "type": type_,
                        "timestamp": moment.isoformat(timespec="seconds"),
                        "localDate": day.isoformat(),
                        "refId": f"seed-{type_}-{index}",
                        "title": rnd.choice(_DEMO_TITLES[type_]),
                        "meta": meta,
                        "deleted": False,
                    }
                )
            day_events.sort(key=lambda e: e["timestamp"])
            events.extend(day_events)
            day += dt.timedelta(days=1)
        gap = rnd.randint(2, 5)
        day += dt.timedelta(days=gap)

    events.sort(key=lambda e: e["timestamp"])
    return events


# --- CLI: консольный просмотр журнала ---------------------------------------


def main(argv: list[str] | None = None) -> int:
    """`python -m activity_service --email you@example.com --last 10`."""
    parser = argparse.ArgumentParser(description="AI Compass: журнал активности (dev)")
    parser.add_argument("--email", help="почта пользователя")
    parser.add_argument("--user-id", type=int, dest="user_id", help="id пользователя")
    parser.add_argument("--last", type=int, default=10, help="сколько последних событий показать")
    parser.add_argument("--db-url", default=os.environ.get("DATABASE_URL", ""), help="DSN PostgreSQL")
    parser.add_argument("--seed", action="store_true", help="заполнить демо-данными")
    parser.add_argument("--clear", action="store_true", help="удалить демо-данные")
    args = parser.parse_args(argv)

    from config import load_dotenv  # noqa: PLC0415 — CLI не должен требовать .env при импорте
    from db import DatabaseService  # noqa: PLC0415

    load_dotenv()
    db = DatabaseService(args.db_url or None)
    db.ensure_schema()  # идемпотентно: создаёт activity_* таблицы при первом запуске

    user_id = args.user_id
    if user_id is None:
        if not args.email:
            parser.error("укажите --email или --user-id")
        user_id = db.find_user_id_by_email(args.email)
        if user_id is None:
            print(f"Пользователь не найден: {args.email}", file=sys.stderr)
            return 2

    service = ActivityService(PostgresActivityStore(db), int(user_id))
    if args.seed:
        result = service.seed_demo_data()
        print(f"Создано демо-событий: {result['created']}, заменено: {result['removed']}")
    if args.clear:
        print(f"Удалено демо-событий: {service.clear_demo_data()}")
    print("\n".join(service.debug_lines(limit=args.last)))
    return 0


if __name__ == "__main__":  # pragma: no cover — тонкая обёртка CLI
    raise SystemExit(main())
