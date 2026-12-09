"""Юнит-тесты журнала активности (activity_service.py) — без Qt и без БД."""

from __future__ import annotations

import datetime as dt
import unittest
from zoneinfo import ZoneInfo

import activity_service as activity
from activity_service import (
    ActivityService,
    InMemoryActivityStore,
    build_demo_events,
    local_date_of,
)

ALMATY = ZoneInfo("Asia/Almaty")
BERLIN = ZoneInfo("Europe/Berlin")
NEW_YORK = ZoneInfo("America/New_York")


class FakeClock:
    """Управляемые часы: тесты сами решают, какой сейчас момент."""

    def __init__(self, moment: dt.datetime) -> None:
        self.moment = moment

    def __call__(self) -> dt.datetime:
        return self.moment


def make_service(
    clock: dt.datetime,
    tz: dt.tzinfo = ALMATY,
) -> tuple[ActivityService, InMemoryActivityStore, FakeClock]:
    store = InMemoryActivityStore()
    fake = FakeClock(clock)
    service = ActivityService(store, user_id=1, tz=tz, clock=fake)
    return service, store, fake


def at(year: int, month: int, day: int, hour: int = 12, minute: int = 0, tz: dt.tzinfo = ALMATY) -> dt.datetime:
    return dt.datetime(year, month, day, hour, minute, tzinfo=tz)


class TestLocalDates(unittest.TestCase):
    """Локальная дата считается в зоне пользователя, а не в UTC."""

    def test_utc_evening_is_next_day_in_almaty(self) -> None:
        moment = dt.datetime(2026, 1, 31, 20, 30, tzinfo=dt.timezone.utc)
        self.assertEqual(local_date_of(moment, ALMATY), dt.date(2026, 2, 1))
        self.assertEqual(local_date_of(moment, dt.timezone.utc), dt.date(2026, 1, 31))

    def test_dst_spring_forward_berlin(self) -> None:
        before = dt.datetime(2026, 3, 29, 0, 30, tzinfo=dt.timezone.utc)  # 01:30 CET (+1)
        after = dt.datetime(2026, 3, 29, 23, 30, tzinfo=dt.timezone.utc)  # 01:30 CEST (+2) next day
        self.assertEqual(local_date_of(before, BERLIN), dt.date(2026, 3, 29))
        self.assertEqual(local_date_of(after, BERLIN), dt.date(2026, 3, 30))
        self.assertEqual(before.astimezone(BERLIN).utcoffset(), dt.timedelta(hours=1))
        self.assertEqual(after.astimezone(BERLIN).utcoffset(), dt.timedelta(hours=2))

    def test_dst_fall_back_berlin(self) -> None:
        # Один и тот же локальный час 02:30 встречается дважды: +2 и +1.
        first = dt.datetime(2026, 10, 25, 0, 30, tzinfo=dt.timezone.utc)
        second = dt.datetime(2026, 10, 25, 1, 30, tzinfo=dt.timezone.utc)
        self.assertEqual(first.astimezone(BERLIN).utcoffset(), dt.timedelta(hours=2))
        self.assertEqual(second.astimezone(BERLIN).utcoffset(), dt.timedelta(hours=1))
        self.assertEqual(local_date_of(first, BERLIN), local_date_of(second, BERLIN))

    def test_date_boundary_new_york_dst_day(self) -> None:
        before = dt.datetime(2026, 3, 8, 4, 59, tzinfo=dt.timezone.utc)  # 23:59 EST, 7 марта
        after = dt.datetime(2026, 3, 8, 5, 0, tzinfo=dt.timezone.utc)  # 00:00 EST, 8 марта
        self.assertEqual(local_date_of(before, NEW_YORK), dt.date(2026, 3, 7))
        self.assertEqual(local_date_of(after, NEW_YORK), dt.date(2026, 3, 8))

    def test_naive_moment_rejected(self) -> None:
        with self.assertRaises(activity.ActivityError):
            local_date_of(dt.datetime(2026, 1, 1, 12, 0))


class TestEventModel(unittest.TestCase):
    """Модель события: ISO-время со смещением и localDate в зоне записи."""

    def test_event_has_required_fields_and_local_date(self) -> None:
        service, _store, _clock = make_service(at(2026, 12, 3, 23, 30))
        event = service.log_event("research", ref_id=7, title="Языки и общение")
        self.assertEqual(
            set(event),
            {"id", "type", "timestamp", "localDate", "refId", "title", "meta", "deleted", "version"},
        )
        self.assertEqual(event["localDate"], "2026-12-03")
        self.assertEqual(event["refId"], "7")
        self.assertEqual(service.get_events()[0]["title"], "Языки и общение")
        parsed = dt.datetime.fromisoformat(event["timestamp"])
        self.assertIsNotNone(parsed.utcoffset())
        self.assertEqual(parsed.utcoffset(), dt.timedelta(hours=5))

    def test_unknown_type_rejected(self) -> None:
        service, _store, _clock = make_service(at(2026, 12, 3))
        with self.assertRaises(activity.ActivityError):
            service.log_event("coffee")
        with self.assertRaises(activity.ActivityError):
            service.get_day_map(type_="coffee")


class TestDayMap(unittest.TestCase):
    def test_aggregation_by_day_and_type(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 1, 10))
        service.log_event("research", title="research-1")
        service.log_event("test", title="test-1")
        clock.moment = at(2026, 12, 1, 18)
        service.log_event("diary", ref_id="d1", title="diary-1")
        clock.moment = at(2026, 12, 2, 9)
        service.log_event("profile", title="profile-1")
        service.log_event("research", title="research-2")

        day_map = service.get_day_map(from_="2026-12-01", to="2026-12-02")
        self.assertEqual(
            day_map,
            {
                "2026-12-01": {"total": 3, "research": 1, "tests": 1, "diary": 1, "profile": 0},
                "2026-12-02": {"total": 2, "research": 1, "tests": 0, "diary": 0, "profile": 1},
            },
        )

    def test_type_filter_and_range(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 1, 10))
        service.log_event("diary", ref_id="d1")
        clock.moment = at(2026, 12, 2, 10)
        service.log_event("diary", ref_id="d2")
        clock.moment = at(2026, 12, 3, 10)
        service.log_event("test")

        self.assertEqual(
            service.get_day_map(from_="2026-12-01", to="2026-12-03", type_="diary"),
            {
                "2026-12-01": {"total": 1, "research": 0, "tests": 0, "diary": 1, "profile": 0},
                "2026-12-02": {"total": 1, "research": 0, "tests": 0, "diary": 1, "profile": 0},
            },
        )
        self.assertEqual(service.get_day_map(from_="2026-12-03", to="2026-12-03"), {
            "2026-12-03": {"total": 1, "research": 0, "tests": 1, "diary": 0, "profile": 0},
        })
        self.assertEqual(service.get_day_map(from_="2027-01-01", to="2027-01-31"), {})


class TestStreaks(unittest.TestCase):
    def _log_day(self, service: ActivityService, clock: FakeClock, day: dt.date) -> None:
        clock.moment = dt.datetime(day.year, day.month, day.day, 12, 0, tzinfo=ALMATY)
        service.log_event("research", title=f"day-{day.isoformat()}")

    def test_today_without_activity_does_not_break_current_streak(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 9))
        for day in (dt.date(2026, 12, 1), dt.date(2026, 12, 2)):
            self._log_day(service, clock, day)
        clock.moment = at(2026, 12, 3, 9)
        self.assertEqual(service.get_streaks(), {"current": 2, "longest": 2})

    def test_today_activity_extends_current_streak(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 9))
        for day in (dt.date(2026, 12, 1), dt.date(2026, 12, 2), dt.date(2026, 12, 3)):
            self._log_day(service, clock, day)
        self.assertEqual(service.get_streaks(), {"current": 3, "longest": 3})

    def test_streak_broken_after_two_empty_days(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 9))
        for day in (dt.date(2026, 11, 25), dt.date(2026, 11, 26), dt.date(2026, 11, 27)):
            self._log_day(service, clock, day)
        clock.moment = at(2026, 12, 5, 9)  # 4 и 5 декабря пусто, «вчера» тоже пусто
        self.assertEqual(service.get_streaks(), {"current": 0, "longest": 3})

    def test_longest_streak_with_gaps(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 20, 9))
        days = [
            dt.date(2026, 12, 1),
            dt.date(2026, 12, 2),
            dt.date(2026, 12, 3),
            dt.date(2026, 12, 4),
            dt.date(2026, 12, 5),  # серия 5
            dt.date(2026, 12, 10),
            dt.date(2026, 12, 11),  # серия 2
            dt.date(2026, 12, 19),
            dt.date(2026, 12, 20),  # серия 2, включает сегодня
        ]
        for day in days:
            self._log_day(service, clock, day)
        # сегодня 20-е — в серии; вчера 19-е тоже
        self.assertEqual(service.get_streaks(), {"current": 2, "longest": 5})

    def test_empty_log(self) -> None:
        service, _store, _clock = make_service(at(2026, 12, 3, 9))
        self.assertEqual(service.get_streaks(), {"current": 0, "longest": 0})


class TestDeduplication(unittest.TestCase):
    def test_diary_edit_session_is_one_event_per_entry_per_day(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 10))
        service.log_event("diary", ref_id="entry-1", title="Черновик")
        clock.moment = at(2026, 12, 3, 11)
        service.log_event("diary", ref_id="entry-1", title="Итоговый заголовок")
        events = service.get_events(type_="diary")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Итоговый заголовок")
        self.assertEqual(events[0]["meta"]["edits"], 2)
        self.assertEqual(events[0]["timestamp"][11:16], "11:00")

    def test_diary_edit_on_another_day_is_new_event(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 10))
        service.log_event("diary", ref_id="entry-1", title="День 1")
        clock.moment = at(2026, 12, 4, 10)
        service.log_event("diary", ref_id="entry-1", title="День 2")
        self.assertEqual(len(service.get_events(type_="diary")), 2)

    def test_profile_at_most_once_per_day(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 10))
        service.log_event("profile", title="Профиль")
        clock.moment = at(2026, 12, 3, 15)
        service.log_event("profile", title="Профиль снова")
        self.assertEqual(len(service.get_events(type_="profile")), 1)
        clock.moment = at(2026, 12, 4, 10)
        service.log_event("profile", title="Профиль следующий день")
        self.assertEqual(len(service.get_events(type_="profile")), 2)

    def test_research_and_test_are_append_only(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 10))
        service.log_event("research", ref_id="i-1", title="Тема")
        service.log_event("research", ref_id="i-1", title="Тема")
        service.log_event("test", ref_id="t-1", title="Тест")
        service.log_event("test", ref_id="t-1", title="Тест")
        self.assertEqual(len(service.get_events(type_="research")), 2)
        self.assertEqual(len(service.get_events(type_="test")), 2)


class TestDeletedSources(unittest.TestCase):
    def test_deleted_source_keeps_event_and_streak(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 2, 10))
        service.log_event("diary", ref_id="entry-9", title="Вечер")
        clock.moment = at(2026, 12, 3, 9)
        service.log_event("research", title="Другое действие")
        before = service.get_day_map()

        self.assertEqual(service.mark_ref_deleted("diary", "entry-9"), 1)
        event = next(e for e in service.get_events() if e["type"] == "diary")
        self.assertTrue(event["deleted"])
        self.assertEqual(service.get_day_map(), before)
        self.assertEqual(service.get_streaks()["current"], 2)


class TestSubscription(unittest.TestCase):
    def test_subscribe_receives_new_and_updated_events(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 10))
        received: list[dict] = []
        unsubscribe = service.subscribe(received.append)
        service.log_event("diary", ref_id="d1", title="Первый")
        clock.moment = at(2026, 12, 3, 12)
        service.log_event("diary", ref_id="d1", title="Второй")
        self.assertEqual(len(received), 2)
        self.assertEqual(received[-1]["meta"]["edits"], 2)
        unsubscribe()
        service.log_event("test")
        self.assertEqual(len(received), 2)


class TestSeed(unittest.TestCase):
    def test_seed_is_realistic_and_marked(self) -> None:
        service, store, _clock = make_service(at(2026, 12, 3, 12))
        result = service.seed_demo_data(today=dt.date(2026, 12, 3))
        events = service.get_events()
        self.assertEqual(result["created"], len(events))
        self.assertGreater(len(events), 200)

        dates = sorted({dt.date.fromisoformat(e["localDate"]) for e in events})
        self.assertGreaterEqual((dates[-1] - dates[0]).days, 330)  # ~12 месяцев
        self.assertTrue(all(e["meta"].get("seed") is True for e in events))
        self.assertGreaterEqual(len({e["type"] for e in events}), 4)

        day_map = service.get_day_map()
        self.assertGreaterEqual(max(bucket["total"] for bucket in day_map.values()), 5)

        # есть и длинные серии, и заметные перерывы
        streaks = service.get_streaks()
        self.assertGreaterEqual(streaks["longest"], 3)
        self.assertGreaterEqual(streaks["current"], 1)
        gaps = [
            (later - earlier).days
            for earlier, later in zip(dates, dates[1:])
            if (later - earlier).days > 1
        ]
        self.assertTrue(any(gap >= 2 for gap in gaps))

    def test_clear_demo_removes_only_seeded(self) -> None:
        service, _store, clock = make_service(at(2026, 12, 3, 12))
        service.log_event("research", title="Реальное действие")
        service.seed_demo_data(today=dt.date(2026, 12, 3))
        self.assertGreater(len(service.get_events()), 200)

        removed = service.clear_demo_data()
        self.assertGreater(removed, 200)
        remaining = service.get_events()
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["title"], "Реальное действие")
        self.assertFalse(remaining[0]["meta"].get("seed"))

    def test_repeated_seed_does_not_duplicate(self) -> None:
        service, _store, _clock = make_service(at(2026, 12, 3, 12))
        first = service.seed_demo_data(today=dt.date(2026, 12, 3))
        second = service.seed_demo_data(today=dt.date(2026, 12, 3))
        self.assertEqual(second["created"], first["created"])
        self.assertGreater(second["removed"], 0)
        self.assertEqual(len(service.get_events()), first["created"])

    def test_build_demo_events_is_deterministic(self) -> None:
        first = build_demo_events(today=dt.date(2026, 12, 3), tz=ALMATY, seed=7)
        second = build_demo_events(today=dt.date(2026, 12, 3), tz=ALMATY, seed=7)
        self.assertEqual([e["timestamp"] for e in first], [e["timestamp"] for e in second])


if __name__ == "__main__":
    unittest.main()
