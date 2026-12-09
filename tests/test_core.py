"""Модульные тесты для проверки аутентификации, валидации, переводов и SQL-безопасности."""

from __future__ import annotations

import ast
import datetime as dt
import pathlib
import unittest

import auth
import compass_planner
import i18n
import test_engine


class TestAuthModule(unittest.TestCase):
    """Тесты хеширования паролей и валидации форм."""

    def test_password_hash_and_verify(self) -> None:
        pw = "Compass2026"
        hashed = auth.hash_password(pw)
        self.assertTrue(hashed.startswith("pbkdf2_sha256$"))
        self.assertTrue(auth.verify_password(pw, hashed))
        self.assertFalse(auth.verify_password("WrongPass1", hashed))

    def test_unique_salts_for_identical_passwords(self) -> None:
        h1 = auth.hash_password("Compass2026")
        h2 = auth.hash_password("Compass2026")
        self.assertNotEqual(h1, h2)

    def test_registration_validation_errors(self) -> None:
        errs = auth.validate_registration_fields("", "bad-email", "abc", False)
        self.assertEqual(errs["name"], "err_name_required")
        self.assertEqual(errs["email"], "err_email_invalid")
        self.assertEqual(errs["password"], "err_password_short")
        self.assertEqual(errs["terms"], "err_terms_required")

    def test_registration_password_requires_letters_and_digits(self) -> None:
        errs_digits = auth.validate_registration_fields("Алина", "alina@example.com", "12345678", True)
        self.assertEqual(errs_digits.get("password"), "err_password_weak")

        errs_letters = auth.validate_registration_fields("Алина", "alina@example.com", "abcdefgh", True)
        self.assertEqual(errs_letters.get("password"), "err_password_weak")

        ok = auth.validate_registration_fields("Алина", "alina@example.com", "Alina2026", True)
        self.assertEqual(ok, {})


class TestI18nCompleteness(unittest.TestCase):
    """Проверка полноты словарей переводов на русский и казахский языки."""

    def test_ru_and_kk_keys_match(self) -> None:
        ru_keys = set(i18n.TRANSLATIONS["ru"].keys())
        kk_keys = set(i18n.TRANSLATIONS["kk"].keys())
        self.assertEqual(ru_keys, kk_keys)

    def test_no_empty_translations(self) -> None:
        for lang, bucket in i18n.TRANSLATIONS.items():
            for key, val in bucket.items():
                self.assertTrue(val.strip(), f"Пустой перевод: {lang}.{key}")

    def test_tr_formatting(self) -> None:
        self.assertIn("Алина", i18n.tr("home_greeting", "ru", name="Алина"))
        self.assertIn("Алина", i18n.tr("home_greeting", "kk", name="Алина"))


class TestSqlAndSyntaxSafety(unittest.TestCase):
    """Проверка синтаксиса всех Python-файлов и отсутствия строковой интерполяции в SQL."""

    def test_all_python_files_parse_cleanly(self) -> None:
        root = pathlib.Path(__file__).resolve().parent.parent
        py_files = [
            p
            for p in root.rglob("*.py")
            if "node_modules" not in p.parts and ".venv" not in p.parts
        ]
        self.assertGreaterEqual(len(py_files), 15)
        for p in py_files:
            src = p.read_text(encoding="utf-8")
            ast.parse(src, filename=str(p))

    def test_db_uses_no_fstring_in_sql_execute(self) -> None:
        root = pathlib.Path(__file__).resolve().parent.parent
        db_src = (root / "db.py").read_text(encoding="utf-8")
        tree = ast.parse(db_src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "execute" and node.args:
                    first_arg = node.args[0]
                    self.assertNotIsInstance(
                        first_arg,
                        ast.JoinedStr,
                        "SQL-запрос в cur.execute не должен использовать f-строки",
                    )


class TestEngineAndCompassLogic(unittest.TestCase):
    """Тесты движка увлекательных тестов, архетипов, шкал и внутреннего компаса."""

    EXPECTED_SLUGS = (
        "discover_interests",
        "what_gives_energy",
        "important_values",
        "learning_style",
        "want_to_try",
        "what_not_fits",
    )

    def test_all_six_tests_have_rich_depth_and_mixed_formats(self) -> None:
        all_types: set[str] = set()
        for slug in self.EXPECTED_SLUGS:
            self.assertIn(slug, test_engine.TEST_CATALOG)
            questions = test_engine.get_test_questions(slug)
            self.assertGreaterEqual(len(questions), 6, f"Мало вопросов в {slug}")
            self.assertLessEqual(len(questions), 8, f"Слишком много вопросов в {slug}")

            q_types = {str(q.get("type")) for q in questions}
            self.assertGreaterEqual(len(q_types), 3, f"Смешанные форматы обязательны в {slug}")
            all_types.update(q_types)

            for q in questions:
                self.assertTrue(str(q.get("ru", "")).strip())
                self.assertTrue(str(q.get("kk", "")).strip())
                qt = q.get("type")
                if qt == "slider":
                    self.assertTrue(str(q.get("min_label_ru", "")).strip())
                    self.assertTrue(str(q.get("max_label_ru", "")).strip())
                    self.assertTrue(str(q.get("min_label_kk", "")).strip())
                    self.assertTrue(str(q.get("max_label_kk", "")).strip())
                else:
                    opts_ru = q.get("options_ru", [])
                    opts_kk = q.get("options_kk", [])
                    weights = q.get("weights", [])
                    self.assertGreaterEqual(len(opts_ru), 2)
                    self.assertEqual(len(opts_ru), len(opts_kk))
                    self.assertEqual(len(opts_ru), len(weights))
                    for item_ru, item_kk in zip(opts_ru, opts_kk):
                        self.assertTrue(str(item_ru).strip())
                        self.assertTrue(str(item_kk).strip())

        self.assertEqual(all_types, {"scenario", "dilemma", "slider", "multiselect"})

    def test_archetypes_and_experiments_are_bilingual(self) -> None:
        self.assertGreaterEqual(len(test_engine.ARCHETYPES), 6)
        for key, arch in test_engine.ARCHETYPES.items():
            self.assertTrue(arch["title_ru"].strip(), key)
            self.assertTrue(arch["title_kk"].strip(), key)
            self.assertTrue(arch["desc_ru"].strip(), key)
            self.assertTrue(arch["desc_kk"].strip(), key)
            self.assertEqual(len(arch["traits"]), 2)
            for tr_k in arch["traits"]:
                self.assertIn(tr_k, test_engine.TRAIT_KEYS)
            self.assertEqual(len(arch["experiments"]), 2)
            for exp in arch["experiments"]:
                self.assertTrue(exp["title_ru"].strip())
                self.assertTrue(exp["title_kk"].strip())
                self.assertTrue(exp["desc_ru"].strip())
                self.assertTrue(exp["desc_kk"].strip())

    def test_normalize_answers_legacy_and_dict(self) -> None:
        norm_list = test_engine.normalize_answers([1, 0, 2], 7)
        self.assertEqual(norm_list, {"0": 1, "1": 0, "2": 2})

        norm_dict = test_engine.normalize_answers({"0": 1, "2": 5, "3": [0, 2], "99": 1}, 6)
        self.assertEqual(norm_dict, {"0": 1, "2": 5, "3": [0, 2]})
        self.assertEqual(test_engine.normalize_answers(None, 6), {})

    def test_evaluate_test_produces_archetype_traits_and_experiments(self) -> None:
        res = test_engine.evaluate_test(
            "discover_interests",
            {"0": 0, "1": 5, "2": 0, "3": [0, 1], "4": 1, "5": 5, "6": 1},
        )
        self.assertIn(res["archetype_key"], test_engine.ARCHETYPES)
        self.assertEqual(len(res["top_traits"]), 4)
        for k, score in res["trait_scores"].items():
            self.assertIn(k, test_engine.TRAIT_KEYS)
            self.assertGreaterEqual(score, 28)
            self.assertLessEqual(score, 98)
        self.assertEqual(len(res["experiments"]), 2)

    def test_synthesize_inner_compass_updates_from_completed_tests(self) -> None:
        empty_compass = test_engine.synthesize_inner_compass([{"slug": "discover_interests", "status": "not_started"}])
        self.assertEqual(empty_compass["completed_count"], 0)
        self.assertEqual(len(empty_compass["traits"]), 2)

        completed_compass = test_engine.synthesize_inner_compass(
            [
                {
                    "slug": "important_values",
                    "status": "completed",
                    "answers_json": {"0": 1, "1": 5, "2": 3, "3": [2, 3, 4], "4": 2, "5": 0, "6": [2, 3]},
                },
                {
                    "slug": "what_gives_energy",
                    "status": "completed",
                    "answers_json": {"0": 2, "1": 5, "2": 1, "3": [1, 2], "4": 1, "5": 1},
                },
            ]
        )
        self.assertEqual(completed_compass["completed_count"], 2)
        self.assertIn(completed_compass["archetype_key"], test_engine.ARCHETYPES)
        self.assertEqual(len(completed_compass["traits"]), 2)
        self.assertTrue(completed_compass["title_ru"].strip())
        self.assertTrue(completed_compass["title_kk"].strip())


class TestCompassPlannerAndDiaryStats(unittest.TestCase):
    """Тесты раздельной статистики дневника, персонального плана недели, шагов и компаса."""

    def test_diary_stats_empty(self) -> None:
        stats = compass_planner.compute_diary_stats([], reference_date=dt.date(2026, 11, 26))
        self.assertEqual(stats["total_days"], 0)
        self.assertEqual(stats["current_streak"], 0)
        self.assertEqual(stats["entries_count"], 0)

    def test_diary_stats_single_entry_today_and_stale(self) -> None:
        ref = dt.date(2026, 11, 26)
        stats_today = compass_planner.compute_diary_stats([{"entry_date": ref}], reference_date=ref)
        self.assertEqual(stats_today["total_days"], 1)
        self.assertEqual(stats_today["current_streak"], 1)

        stats_yesterday = compass_planner.compute_diary_stats(
            [{"entry_date": ref - dt.timedelta(days=1)}], reference_date=ref
        )
        self.assertEqual(stats_yesterday["total_days"], 1)
        self.assertEqual(stats_yesterday["current_streak"], 1)

        stats_stale = compass_planner.compute_diary_stats(
            [{"entry_date": ref - dt.timedelta(days=3)}], reference_date=ref
        )
        self.assertEqual(stats_stale["total_days"], 1)
        self.assertEqual(stats_stale["current_streak"], 0)

    def test_diary_stats_consecutive_days_with_duplicates(self) -> None:
        ref = dt.date(2026, 11, 26)
        entries = [
            {"entry_date": ref},
            {"entry_date": ref},
            {"entry_date": ref - dt.timedelta(days=1)},
            {"entry_date": ref - dt.timedelta(days=2)},
        ]
        stats = compass_planner.compute_diary_stats(entries, reference_date=ref)
        self.assertEqual(stats["entries_count"], 4)
        self.assertEqual(stats["total_days"], 3)
        self.assertEqual(stats["current_streak"], 3)

    def test_diary_stats_gaps_break_streak_keep_total(self) -> None:
        ref = dt.date(2026, 11, 26)
        entries = [
            {"entry_date": ref},
            {"entry_date": ref - dt.timedelta(days=1)},
            {"entry_date": ref - dt.timedelta(days=2)},
            {"entry_date": ref - dt.timedelta(days=4)},
        ]
        stats = compass_planner.compute_diary_stats(entries, reference_date=ref)
        self.assertEqual(stats["total_days"], 4)
        self.assertEqual(stats["current_streak"], 3)

    def test_personalized_daily_task_uses_interests_and_fallback(self) -> None:
        interests = [
            {
                "slug": "languages",
                "title_ru": "Языки и общение",
                "title_kk": "Тілдер және қарым-қатынас",
                "status": "in_progress",
                "is_saved": True,
                "level_key": "high",
                "progress_current": 2,
                "progress_total": 5,
                "experiments_count": 5,
            }
        ]
        task = compass_planner.build_personalized_daily_task(
            {"daily_pace_minutes": 15}, interests, [], [], task_date=dt.date(2026, 11, 26)
        )
        self.assertEqual(task["interest_slug"], "languages")
        self.assertIn("Языки и общение", task["reason_ru"])
        self.assertIn("Тілдер және қарым-қатынас", task["reason_kk"])
        self.assertGreaterEqual(task["duration_minutes"], 5)
        self.assertLessEqual(task["duration_minutes"], 15)

        fallback = compass_planner.build_personalized_daily_task(
            {"daily_pace_minutes": 15}, [], [], [], task_date=dt.date(2026, 11, 26)
        )
        self.assertEqual(fallback["interest_slug"], "general")
        self.assertTrue(fallback["reason_ru"].strip())
        self.assertTrue(fallback["reason_kk"].strip())

    def test_weekly_plan_has_2_to_3_actions_and_replacement_differs(self) -> None:
        interests = [
            {
                "slug": "travel",
                "title_ru": "Путешествия",
                "title_kk": "Саяхат",
                "status": "in_progress",
                "is_saved": False,
                "experiments_count": 4,
            },
            {
                "slug": "learning",
                "title_ru": "Обучение",
                "title_kk": "Оқу және даму",
                "status": "in_progress",
                "is_saved": True,
                "experiments_count": 6,
            },
        ]
        plan = compass_planner.build_weekly_plan({"daily_pace_minutes": 15}, interests, [], [], limit=3)
        self.assertGreaterEqual(len(plan), 2)
        self.assertLessEqual(len(plan), 3)
        keys = {item["action_key"] for item in plan}
        self.assertEqual(len(keys), len(plan))
        for item in plan:
            self.assertGreaterEqual(item["duration_minutes"], 5)
            self.assertLessEqual(item["duration_minutes"], 15)
            self.assertTrue(item["reason_ru"].strip())
            self.assertTrue(item["reason_kk"].strip())

        replacement = compass_planner.pick_replacement_weekly_item(
            {"daily_pace_minutes": 15}, interests, [], [], keys
        )
        self.assertNotIn(replacement["action_key"], keys)
        self.assertTrue(replacement["title_ru"].strip())
        self.assertTrue(replacement["title_kk"].strip())

    def test_interest_next_step_builtin_and_custom(self) -> None:
        builtin = compass_planner.get_interest_next_step({"slug": "languages", "progress_current": 2})
        self.assertTrue(builtin["next_step_ru"].strip())
        self.assertTrue(builtin["next_step_kk"].strip())
        self.assertGreaterEqual(builtin["duration_minutes"], 5)

        custom = compass_planner.get_interest_next_step(
            {"slug": "custom_123", "title_ru": "Астрономия", "title_kk": "Астрономия", "progress_current": 1}
        )
        self.assertIn("Астрономия", custom["next_step_ru"])
        self.assertIn("Астрономия", custom["next_step_kk"])

    def test_compass_angle_and_reduce_motion(self) -> None:
        self.assertEqual(compass_planner.compute_compass_angle("languages"), compass_planner.FOCUS_ANGLES["languages"])
        a_custom = compass_planner.compute_compass_angle("custom_art")
        self.assertGreaterEqual(a_custom, -120.0)
        self.assertLessEqual(a_custom, 120.0)
        self.assertFalse(compass_planner.should_reduce_motion(False, False))
        self.assertTrue(compass_planner.should_reduce_motion(True, False))
        self.assertTrue(compass_planner.should_reduce_motion(False, True))

    def test_resolve_active_focus_priority_and_fallback(self) -> None:
        interests = [
            {
                "slug": "languages",
                "title_ru": "Языки и общение",
                "title_kk": "Тілдер және қарым-қатынас",
                "status": "in_progress",
                "is_saved": True,
                "level_key": "high",
                "progress_current": 2,
                "progress_total": 5,
            },
            {
                "slug": "travel",
                "title_ru": "Путешествия",
                "title_kk": "Саяхат",
                "status": "saved",
                "is_saved": True,
                "level_key": "growing",
                "progress_current": 1,
                "progress_total": 4,
            },
        ]
        # 1. Выбранный пользователем интерес имеет приоритет
        sel = compass_planner.resolve_active_focus(
            interests, {"interest_slug": "languages"}, preferred_slug="travel"
        )
        self.assertEqual(sel["slug"], "travel")
        self.assertEqual(sel["title_ru"], "Путешествия")
        self.assertEqual(sel["angle"], compass_planner.FOCUS_ANGLES["travel"])

        # 2. При загрузке дашборда берётся фокус задания дня или ведущий интерес
        loaded = compass_planner.resolve_active_focus(interests, {"interest_slug": "languages"})
        self.assertEqual(loaded["slug"], "languages")
        self.assertEqual(loaded["angle"], compass_planner.FOCUS_ANGLES["languages"])

        inferred = compass_planner.resolve_active_focus(interests, {"interest_slug": "general"})
        self.assertEqual(inferred["slug"], "languages")

        # 3. Запасной фокус, если данных ещё нет
        sparse = compass_planner.resolve_active_focus([], {})
        self.assertEqual(sparse["slug"], "general")
        self.assertEqual(sparse["angle"], compass_planner.FOCUS_ANGLES["general"])

    def test_compass_widget_defines_qproperty_animation_and_api(self) -> None:
        root = pathlib.Path(__file__).resolve().parent.parent
        src = (root / "widgets" / "compass.py").read_text(encoding="utf-8")
        self.assertIn("class CompassWidget", src)
        self.assertIn("QPropertyAnimation", src)
        self.assertIn("needleAngle", src)
        self.assertIn("set_active_focus", src)
        init_src = (root / "widgets" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("CompassWidget", init_src)


if __name__ == "__main__":
    unittest.main()
