"""Точка входа десктопного приложения AI Compass (PySide6 + PostgreSQL)."""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from activity_service import ActivityService, PostgresActivityStore
from auth import clear_local_session_token, load_local_session_token
from compass_planner import should_reduce_motion
from config import is_dev_mode, load_dotenv
from db import DatabaseService, DbTaskRunner
from i18n import I18nManager
from screens import (
    AuthScreen,
    DiaryScreen,
    ExploreScreen,
    HelpScreen,
    HomeScreen,
    ProfileScreen,
    SettingsScreen,
    TestsScreen,
)
from theme import ThemeManager, ThemePalette, detect_system_reduce_motion
from widgets import BrandLogoWidget, GlassBackdrop, GlassCard, SidebarButton, TopBar
from widgets.motion import set_reduced_motion as set_global_reduced_motion
from widgets.dialogs import (
    AddInterestDialog,
    ConfirmDialog,
    DiaryEntryDialog,
    EditProfileDialog,
    ExperimentReflectionDialog,
    ExploreInterestDialog,
    InfoDialog,
    OnboardingDialog,
    SupportDialog,
    TestResultDialog,
    TestRunnerDialog,
    set_dialog_reduced_motion,
)


class AnimatedStack(QStackedWidget):
    """Стек экранов с плавной анимацией прозрачности при переключении."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._anim: QPropertyAnimation | None = None
        self._reduced_motion = False

    def set_reduced_motion(self, reduced: bool) -> None:
        self._reduced_motion = bool(reduced)

    def switch_to(self, widget: QWidget) -> None:
        if self.currentWidget() is widget:
            return
        self.setCurrentWidget(widget)
        if self._reduced_motion:
            return
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(170)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: widget.setGraphicsEffect(None))
        anim.start()
        self._anim = anim


class MainWorkspace(QWidget):
    """Основное рабочее пространство с боковой панелью, TopBar и 7 экранами."""

    reducedMotionChanged = Signal(bool)

    def __init__(
        self,
        db: DatabaseService,
        runner: DbTaskRunner,
        i18n: I18nManager,
        theme: ThemeManager,
        on_logout: Any,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._db = db
        self._runner = runner
        self._i18n = i18n
        self._theme = theme
        self._on_logout = on_logout
        self._user_id: int | None = None
        self._activity: ActivityService | None = None
        self._dashboard: dict[str, Any] = {}
        self._current_page = "home"
        self._prompted_onboarding_users: set[int] = set()
        self._last_reminder_date: dt.date | None = None

        self._reminder_timer = QTimer(self)
        self._reminder_timer.setInterval(60_000)
        self._reminder_timer.timeout.connect(self._check_scheduled_reminder)
        self._reminder_timer.start()

        palette = theme.palette
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(18)

        # Левая стеклянная боковая панель
        self._sidebar = GlassCard(palette, variant="sidebar", radius=24, hoverable=False, parent=self)
        self._sidebar.setFixedWidth(236)
        sb_l = QVBoxLayout(self._sidebar)
        sb_l.setContentsMargins(16, 20, 16, 18)
        sb_l.setSpacing(8)

        # Бренд
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        self._logo = BrandLogoWidget(34, self._sidebar)
        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(1)
        self._brand_title = QLabel("AI Compass", self._sidebar)
        self._brand_sub = QLabel(self._sidebar)
        brand_txt.addWidget(self._brand_title)
        brand_txt.addWidget(self._brand_sub)
        brand_row.addWidget(self._logo)
        brand_row.addLayout(brand_txt, 1)
        sb_l.addLayout(brand_row)
        sb_l.addSpacing(14)

        # Основные разделы навигации
        self._nav_buttons: dict[str, tuple[SidebarButton, str]] = {}
        for key, icon, i18n_key in [
            ("home", "home", "nav_home"),
            ("explore", "explore", "nav_explore"),
            ("tests", "tests", "nav_tests"),
            ("diary", "diary", "nav_diary"),
            ("profile", "profile", "nav_profile"),
        ]:
            btn = SidebarButton(icon, i18n.t(i18n_key), palette, parent=self._sidebar)
            btn.clicked.connect(lambda _c=False, k=key: self.navigate(k))
            self._nav_buttons[key] = (btn, i18n_key)
            sb_l.addWidget(btn)

        sb_l.addStretch(1)

        # Мотивационная карточка внизу бокового меню
        self._sb_card = GlassCard(palette, variant="yellow", radius=18, hoverable=False, with_shadow=False, parent=self._sidebar)
        sc_l = QVBoxLayout(self._sb_card)
        sc_l.setContentsMargins(14, 14, 14, 12)
        sc_l.setSpacing(6)
        self._sb_card_title = QLabel(self._sb_card)
        self._sb_card_title.setWordWrap(True)
        self._sb_card_body = QLabel(self._sb_card)
        self._sb_card_body.setWordWrap(True)
        self._sb_card_star = QLabel("✦", self._sb_card)
        self._sb_card_star.setAlignment(Qt.AlignmentFlag.AlignRight)
        sc_l.addWidget(self._sb_card_title)
        sc_l.addWidget(self._sb_card_body)
        sc_l.addWidget(self._sb_card_star)
        sb_l.addWidget(self._sb_card)
        sb_l.addSpacing(8)

        # Нижние пункты: Настройки и Помощь
        for key, icon, i18n_key in [
            ("settings", "settings", "nav_settings"),
            ("help", "help", "nav_help"),
        ]:
            btn = SidebarButton(icon, i18n.t(i18n_key), palette, parent=self._sidebar)
            btn.clicked.connect(lambda _c=False, k=key: self.navigate(k))
            self._nav_buttons[key] = (btn, i18n_key)
            sb_l.addWidget(btn)

        root.addWidget(self._sidebar)

        # Правая рабочая область: TopBar + AnimatedStack
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(8)

        self._topbar = TopBar(i18n, palette, parent=self)
        self._topbar.navigateRequested.connect(self.navigate)
        self._topbar.logoutRequested.connect(self._on_logout)
        self._topbar.searchSubmitted.connect(self._on_global_search)
        right_col.addWidget(self._topbar)

        self._stack = AnimatedStack(self)
        right_col.addWidget(self._stack, 1)
        root.addLayout(right_col, 1)

        # Инициализация всех 7 экранов
        self._home_screen = HomeScreen(i18n, palette, self)
        self._explore_screen = ExploreScreen(i18n, palette, self)
        self._tests_screen = TestsScreen(i18n, palette, self)
        self._diary_screen = DiaryScreen(i18n, palette, self)
        self._profile_screen = ProfileScreen(i18n, palette, self)
        self._settings_screen = SettingsScreen(i18n, palette, self)
        self._help_screen = HelpScreen(i18n, palette, self)

        self._pages: dict[str, tuple[QWidget, str]] = {
            "home": (self._home_screen, "nav_home"),
            "explore": (self._explore_screen, "nav_explore"),
            "tests": (self._tests_screen, "nav_tests"),
            "diary": (self._diary_screen, "nav_diary"),
            "profile": (self._profile_screen, "nav_profile"),
            "settings": (self._settings_screen, "nav_settings"),
            "help": (self._help_screen, "nav_help"),
        }
        for widget, _nav in self._pages.values():
            self._stack.addWidget(widget)

        self._connect_screen_signals()
        self.set_palette(palette)
        self.retranslate()
        self.navigate("home")

    def _connect_screen_signals(self) -> None:
        # Главная
        self._home_screen.navigateRequested.connect(self.navigate)
        self._home_screen.dailyTaskActionRequested.connect(self._on_daily_task_action)
        self._home_screen.exploreInterestRequested.connect(self._open_explore_dialog)
        self._home_screen.quickTestRequested.connect(lambda: self.navigate("tests"))
        self._home_screen.quickDiaryRequested.connect(lambda: self._open_diary_dialog(None, ""))
        self._home_screen.weeklyStatusRequested.connect(self._on_weekly_status)
        self._home_screen.weeklyReplaceRequested.connect(self._on_weekly_replace)

        # Исследование
        self._explore_screen.addInterestRequested.connect(self._open_add_interest_dialog)
        self._explore_screen.exploreInterestRequested.connect(self._open_explore_dialog)
        self._explore_screen.toggleSaveRequested.connect(self._on_toggle_save_interest)
        self._explore_screen.interestFocused.connect(
            lambda slug: self._home_screen.focus_compass(slug, highlight=True)
        )

        # Тесты
        self._tests_screen.takeTestRequested.connect(lambda t: self._open_test_runner(t, False))
        self._tests_screen.viewResultRequested.connect(self._open_test_result)

        # Дневник
        self._diary_screen.newEntryRequested.connect(lambda pre: self._open_diary_dialog(None, pre))
        self._diary_screen.editEntryRequested.connect(lambda entry: self._open_diary_dialog(entry, ""))

        # Профиль
        self._profile_screen.editProfileRequested.connect(self._open_edit_profile_dialog)
        self._profile_screen.logoutRequested.connect(self._on_logout)
        self._profile_screen.navigateRequested.connect(self.navigate)
        self._profile_screen.onboardingRequested.connect(self._open_onboarding_dialog)

        # Настройки
        self._settings_screen.saveSettingsRequested.connect(self._on_save_settings)
        self._settings_screen.changePasswordRequested.connect(self._on_change_password)
        self._settings_screen.exportDataRequested.connect(self._on_export_data)
        self._settings_screen.resetProgressRequested.connect(self._on_reset_progress)
        self._settings_screen.seedDemoRequested.connect(self._on_seed_demo)
        self._settings_screen.clearDemoRequested.connect(self._on_clear_demo)

        # Помощь
        self._help_screen.supportRequested.connect(self._open_support_dialog)

    def _apply_reduced_motion(self, user_reduce: bool) -> None:
        reduced = should_reduce_motion(user_reduce, detect_system_reduce_motion())
        set_global_reduced_motion(reduced)
        set_dialog_reduced_motion(reduced)
        self._stack.set_reduced_motion(reduced)
        self._home_screen.set_reduced_motion(reduced)
        self._explore_screen.set_reduced_motion(reduced)
        self._tests_screen.set_reduced_motion(reduced)
        self._diary_screen.set_reduced_motion(reduced)
        self.reducedMotionChanged.emit(reduced)

    def load_user(self, user_id: int) -> None:
        self._user_id = user_id
        self._activity = ActivityService(PostgresActivityStore(self._db), user_id)
        self._last_reminder_date = None
        self._home_screen.reset_compass()
        self.refresh_dashboard()

    def refresh_dashboard(self) -> None:
        if self._user_id is None:
            return
        self._runner.run(
            self._db.get_dashboard_data,
            self._user_id,
            on_success=self._apply_dashboard_data,
            on_error=self._show_error,
        )

    def _apply_dashboard_data(self, data: dict[str, Any]) -> None:
        self._dashboard = data
        user = data.get("user") or {}
        self._topbar.set_user_name(str(user.get("name", "А")))
        self._apply_reduced_motion(bool(user.get("reduce_animations", False)))

        self._home_screen.set_data(data)
        self._explore_screen.set_data(data.get("interests") or [])
        self._tests_screen.set_data(data.get("tests") or [])
        self._diary_screen.set_data(data)
        self._profile_screen.set_data(data)
        self._settings_screen.set_data(user)

        if (
            self._user_id is not None
            and self._user_id not in self._prompted_onboarding_users
            and not bool(user.get("onboarding_completed", False))
            and not bool(user.get("onboarding_skipped", False))
        ):
            self._prompted_onboarding_users.add(self._user_id)
            QTimer.singleShot(140, self._open_onboarding_dialog)

    def navigate(self, key: str) -> None:
        if key not in self._pages:
            return
        self._current_page = key
        widget, nav_key = self._pages[key]
        self._stack.switch_to(widget)
        self._topbar.set_section(nav_key)
        for k, (btn, _ik) in self._nav_buttons.items():
            btn.set_active(k == key)

    def _on_global_search(self, query: str) -> None:
        q = query.strip()
        if self._current_page == "explore":
            self._explore_screen.set_search_query(q)
        elif self._current_page == "tests":
            self._tests_screen.set_search_query(q)
        elif self._current_page == "help":
            self._help_screen.set_search_query(q)
        else:
            self.navigate("diary")
            self._diary_screen.set_search_query(q)

    # --- Действия с базой данных в фоновом потоке ---

    def _on_daily_task_action(self, status: str) -> None:
        if self._user_id is None:
            return

        def _after(res: dict[str, Any]) -> None:
            self.refresh_dashboard()
            if status == "completed" and res:
                self._prompt_experiment_reflection(res, is_weekly=False)

        self._runner.run(
            self._db.update_daily_task_status,
            self._user_id,
            status,
            on_success=_after,
            on_error=self._show_error,
        )

    def _on_weekly_status(self, item_id: int, status: str) -> None:
        if self._user_id is None:
            return

        def _after(res: dict[str, Any]) -> None:
            self.refresh_dashboard()
            if status == "completed" and res:
                self._prompt_experiment_reflection(res, is_weekly=True)

        self._runner.run(
            self._db.update_weekly_plan_status,
            self._user_id,
            item_id,
            status,
            on_success=_after,
            on_error=self._show_error,
        )

    def _on_weekly_replace(self, item_id: int) -> None:
        if self._user_id is None:
            return
        self._runner.run(
            self._db.replace_weekly_plan_item,
            self._user_id,
            item_id,
            on_success=lambda _r: self.refresh_dashboard(),
            on_error=self._show_error,
        )

    def _prompt_experiment_reflection(self, item_row: dict[str, Any], is_weekly: bool) -> None:
        if self._user_id is None:
            return
        lang = self._i18n.lang
        task_title = str(item_row.get("title_kk" if lang == "kk" else "title_ru") or "")
        dlg = ExperimentReflectionDialog(task_title, self._i18n, self._theme.palette, parent=self)
        if not dlg.exec():
            return
        vals = dlg.values()
        liked_text = str(vals.get("liked_text", "")).strip()
        want_more = vals.get("want_more")
        if not liked_text and want_more is None:
            return
        slug = str(item_row.get("interest_slug") or "general")
        row_id = int(item_row["id"]) if item_row.get("id") is not None else None
        self._runner.run(
            self._db.save_experiment_note,
            self._user_id,
            slug,
            liked_text,
            want_more,
            None if is_weekly else row_id,
            row_id if is_weekly else None,
            on_success=lambda _r: self.refresh_dashboard(),
            on_error=self._show_error,
        )

    def _open_onboarding_dialog(self) -> None:
        if self._user_id is None:
            return
        dlg = OnboardingDialog(self._i18n, self._theme.palette, parent=self)
        if dlg.exec():
            vals = dlg.values()
            skipped = bool(vals.get("skipped", False))
            slugs = list(vals.get("selected_slugs") or [])
            goal_key = str(vals.get("goal_key") or "discover")
        else:
            skipped = True
            slugs = []
            goal_key = ""

        def _after_onboarding(_r: Any) -> None:
            self.refresh_dashboard()
            if not skipped and slugs:
                self._home_screen.focus_compass(slugs[0], highlight=True)

        self._runner.run(
            self._db.complete_onboarding,
            self._user_id,
            goal_key,
            slugs,
            skipped,
            on_success=_after_onboarding,
            on_error=self._show_error,
        )

    def _check_scheduled_reminder(self) -> None:
        user = self._dashboard.get("user") or {}
        if not user or not bool(user.get("reminders_enabled", False)):
            return
        if not (bool(user.get("notify_daily_task", False)) or bool(user.get("notify_diary_time", False))):
            return
        now = dt.datetime.now()
        today = now.date()
        if self._last_reminder_date == today:
            return
        target_hhmm = str(user.get("notify_time") or "20:00")[:5]
        if now.strftime("%H:%M") != target_hhmm:
            return
        self._last_reminder_date = today
        InfoDialog(
            self._i18n.t("reminder_popup_title"),
            self._i18n.t("reminder_popup_body"),
            self._i18n.t("ok"),
            self._theme.palette,
            parent=self,
        ).exec()

    # --- Журнал активности (activity_service.py) ---

    def _log_event(self, type_: str, **payload: Any) -> None:
        """Одна строка в журнал; сбой журнала не должен ломать само действие."""
        if self._activity is None:
            return
        try:
            self._activity.log_event(type_, **payload)
        except Exception as exc:  # noqa: BLE001
            if is_dev_mode():
                print(f"[activity] не удалось записать {type_}: {exc}", file=sys.stderr)

    def _after_interest_added(self, result: dict[str, Any]) -> None:
        self._log_event(
            "research",
            ref_id=result.get("id"),
            title=str(result.get("title_ru") or ""),
            meta={"phase": "started"},
        )
        self.refresh_dashboard()

    def _after_research_step(self, result: dict[str, Any]) -> None:
        current = int(result.get("progress_current") or 0)
        total = int(result.get("progress_total") or 0)
        self._log_event(
            "research",
            ref_id=result.get("id"),
            title=str(result.get("title_ru") or ""),
            meta={"phase": "completed" if total and current >= total else "step"},
        )
        self.refresh_dashboard()

    def _after_diary_saved(self, entry_id: Any, vals: dict[str, Any]) -> None:
        self._log_event(
            "diary",
            ref_id=entry_id,
            title=str(vals.get("title") or ""),
            meta={"mood": vals.get("mood_key"), "interest": vals.get("interest_slug")},
        )
        self.refresh_dashboard()

    def _after_diary_deleted(self, entry_id: int) -> None:
        if self._activity is not None:
            try:
                self._activity.mark_ref_deleted("diary", entry_id)
            except Exception as exc:  # noqa: BLE001
                if is_dev_mode():
                    print(f"[activity] не удалось пометить удаление: {exc}", file=sys.stderr)
        self.refresh_dashboard()

    def _after_profile_updated(self, vals: dict[str, Any]) -> None:
        self._log_event(
            "profile",
            title=str(vals.get("name") or ""),
            meta={"fields": ["name", "role", "bio", "goal", "pace"]},
        )
        self.refresh_dashboard()

    def _on_seed_demo(self) -> None:
        if self._activity is None:
            return
        self._runner.run(
            self._activity.seed_demo_data,
            on_success=self._after_demo_seeded,
            on_error=self._show_error,
        )

    def _after_demo_seeded(self, result: dict[str, Any]) -> None:
        self.refresh_dashboard()
        self._print_activity_debug()
        InfoDialog(
            self._i18n.t("settings_dev_title"),
            self._i18n.t("dev_seed_done", n=int(result.get("created", 0))),
            self._i18n.t("ok"),
            self._theme.palette,
            parent=self,
        ).exec()

    def _on_clear_demo(self) -> None:
        if self._activity is None:
            return
        self._runner.run(
            self._activity.clear_demo_data,
            on_success=self._after_demo_cleared,
            on_error=self._show_error,
        )

    def _after_demo_cleared(self, removed: int) -> None:
        self.refresh_dashboard()
        self._print_activity_debug()
        InfoDialog(
            self._i18n.t("settings_dev_title"),
            self._i18n.t("dev_seed_clear_done", n=int(removed or 0)),
            self._i18n.t("ok"),
            self._theme.palette,
            parent=self,
        ).exec()

    def _print_activity_debug(self) -> None:
        """Dev-консоль: последние 10 событий и серии (см. activity_service)."""
        if not is_dev_mode() or self._activity is None:
            return
        try:
            print("\n".join(self._activity.debug_lines(limit=10)), flush=True)
        except Exception:  # noqa: BLE001
            pass

    def _open_add_interest_dialog(self) -> None:
        if self._user_id is None:
            return
        dlg = AddInterestDialog(self._i18n, self._theme.palette, parent=self)
        if dlg.exec():
            vals = dlg.values()
            self._runner.run(
                self._db.add_interest,
                self._user_id,
                vals["title"],
                vals["desc"],
                vals["level_key"],
                vals["accent_color"],
                on_success=self._after_interest_added,
                on_error=self._show_error,
            )

    def _open_explore_dialog(self, interest: dict[str, Any]) -> None:
        if self._user_id is None:
            return
        dlg = ExploreInterestDialog(interest, self._i18n, self._theme.palette, parent=self)
        if dlg.exec():
            self._runner.run(
                self._db.advance_interest_step,
                self._user_id,
                int(interest["id"]),
                on_success=self._after_research_step,
                on_error=self._show_error,
            )

    def _on_toggle_save_interest(self, interest_id: int) -> None:
        if self._user_id is None:
            return
        self._runner.run(
            self._db.toggle_save_interest,
            self._user_id,
            interest_id,
            on_success=lambda _r: self.refresh_dashboard(),
            on_error=self._show_error,
        )

    def _open_test_runner(self, test_data: dict[str, Any], restart: bool) -> None:
        if self._user_id is None:
            return
        dlg = TestRunnerDialog(
            test_data, self._i18n, self._theme.palette, restart=restart, parent=self
        )
        if dlg.exec():
            res = dlg.result_payload()
            updated_test = dict(test_data)
            updated_test["current_question"] = int(res["current_question"])
            updated_test["answers_json"] = res["answers"]
            updated_test["status"] = "completed" if res["completed"] else "in_progress"
            updated_test["result_summary_ru"] = res["result_ru"]
            updated_test["result_summary_kk"] = res["result_kk"]

            def _after_save(_r: Any) -> None:
                self.refresh_dashboard()
                if res["completed"]:
                    self._log_event(
                        "test",
                        ref_id=int(test_data["id"]),
                        title=str(test_data.get("title_ru") or ""),
                        meta={
                            "slug": str(test_data.get("slug") or ""),
                            "answers": len(res["answers"]),
                        },
                    )
                    self._open_test_result(updated_test)

            self._runner.run(
                self._db.save_test_progress,
                self._user_id,
                int(test_data["id"]),
                int(res["current_question"]),
                res["answers"],
                bool(res["completed"]),
                res["result_ru"],
                res["result_kk"],
                on_success=_after_save,
                on_error=self._show_error,
            )

    def _on_add_test_experiment(self, exp: dict[str, Any]) -> None:
        if self._user_id is None:
            return
        self._runner.run(
            self._db.add_experiment_as_interest,
            self._user_id,
            exp,
            on_success=lambda _r: self.refresh_dashboard(),
            on_error=self._show_error,
        )

    def _open_test_result(self, test_data: dict[str, Any]) -> None:
        dlg = TestResultDialog(test_data, self._i18n, self._theme.palette, parent=self)
        dlg.addExperimentRequested.connect(self._on_add_test_experiment)
        dlg.exec()
        if dlg.retake_requested:
            self._open_test_runner(test_data, restart=True)

    def _open_diary_dialog(self, entry: dict[str, Any] | None, prefill_title: str) -> None:
        if self._user_id is None:
            return
        interests = self._dashboard.get("interests") or []
        dlg = DiaryEntryDialog(
            self._i18n,
            self._theme.palette,
            interests,
            entry=entry,
            prefill_title=prefill_title,
            parent=self,
        )
        if not dlg.exec():
            return
        if entry is not None and dlg.delete_requested:
            self._runner.run(
                self._db.delete_diary_entry,
                self._user_id,
                int(entry["id"]),
                on_success=lambda _r: self._after_diary_deleted(int(entry["id"])),
                on_error=self._show_error,
            )
            return

        vals = dlg.values()
        if entry is None:
            self._runner.run(
                self._db.create_diary_entry,
                self._user_id,
                vals["entry_date"],
                vals["title"],
                vals["content"],
                vals["mood_key"],
                vals["interest_slug"],
                vals["tag_ru"],
                vals["tag_kk"],
                on_success=lambda created: self._after_diary_saved(created.get("id"), vals),
                on_error=self._show_error,
            )
        else:
            self._runner.run(
                self._db.update_diary_entry,
                self._user_id,
                int(entry["id"]),
                vals["entry_date"],
                vals["title"],
                vals["content"],
                vals["mood_key"],
                vals["interest_slug"],
                vals["tag_ru"],
                vals["tag_kk"],
                on_success=lambda _r: self._after_diary_saved(int(entry["id"]), vals),
                on_error=self._show_error,
            )

    def _open_edit_profile_dialog(self) -> None:
        if self._user_id is None:
            return
        user = self._dashboard.get("user") or {}
        dlg = EditProfileDialog(user, self._i18n, self._theme.palette, parent=self)
        if dlg.exec():
            vals = dlg.values()
            self._runner.run(
                self._db.update_profile,
                self._user_id,
                vals["name"],
                vals["role_badge"],
                vals["bio"],
                vals["research_goal"],
                vals["daily_pace_minutes"],
                self._i18n.lang,
                on_success=lambda _r: self._after_profile_updated(vals),
                on_error=self._show_error,
            )

    def _on_save_settings(self, payload: dict[str, Any]) -> None:
        if self._user_id is None:
            return
        # Применяем язык, тему и настройки анимации сразу без перезапуска
        self._i18n.set_language(payload["language"])
        self._theme.set_mode(payload["theme_mode"])
        self._apply_reduced_motion(bool(payload.get("reduce_animations", False)))
        self._runner.run(
            self._db.update_settings,
            self._user_id,
            payload,
            on_success=lambda _r: self.refresh_dashboard(),
            on_error=self._show_error,
        )

    def _on_change_password(self, old_pw: str, new_pw: str) -> None:
        if self._user_id is None:
            return
        self._runner.run(
            self._db.change_password,
            self._user_id,
            old_pw,
            new_pw,
            on_success=self._settings_screen.show_password_feedback,
            on_error=self._show_error,
        )

    def _on_export_data(self) -> None:
        if self._user_id is None:
            return
        default_path = str(Path.home() / "ai_compass_export.json")
        path, _ = QFileDialog.getSaveFileName(
            self,
            self._i18n.t("settings_data_export_title"),
            default_path,
            "JSON (*.json)",
        )
        if not path:
            return

        def _do_export(uid: int, out_path: str) -> str:
            raw = self._db.export_user_data(uid)
            Path(out_path).write_text(raw, encoding="utf-8")
            return out_path

        self._runner.run(
            _do_export,
            self._user_id,
            path,
            on_success=lambda p: InfoDialog(
                self._i18n.t("settings_data_export_title"),
                self._i18n.t("settings_data_export_ok", path=p),
                self._i18n.t("ok"),
                self._theme.palette,
                parent=self,
            ).exec(),
            on_error=self._show_error,
        )

    def _on_reset_progress(self) -> None:
        if self._user_id is None:
            return
        confirm = ConfirmDialog(
            self._i18n.t("settings_data_reset_title"),
            self._i18n.t("settings_data_reset_confirm"),
            self._i18n.t("settings_data_reset_btn"),
            self._i18n.t("cancel"),
            self._theme.palette,
            parent=self,
        )
        if not confirm.exec():
            return
        self._runner.run(
            self._db.clear_diary_and_progress,
            self._user_id,
            on_success=lambda _r: (
                self.refresh_dashboard(),
                InfoDialog(
                    self._i18n.t("settings_data_reset_title"),
                    self._i18n.t("settings_data_reset_done"),
                    self._i18n.t("ok"),
                    self._theme.palette,
                    parent=self,
                ).exec(),
            ),
            on_error=self._show_error,
        )

    def _open_support_dialog(self) -> None:
        if self._user_id is None:
            return
        dlg = SupportDialog(self._i18n, self._theme.palette, parent=self)
        if dlg.exec():
            vals = dlg.values()
            self._runner.run(
                self._db.create_support_request,
                self._user_id,
                vals["subject"],
                vals["message"],
                on_success=lambda _r: InfoDialog(
                    self._i18n.t("dlg_support_title"),
                    self._i18n.t("dlg_support_sent"),
                    self._i18n.t("ok"),
                    self._theme.palette,
                    parent=self,
                ).exec(),
                on_error=self._show_error,
            )

    def _show_error(self, msg: str) -> None:
        InfoDialog(
            self._i18n.t("db_error_title"),
            f"{self._i18n.t('db_error_hint')}\n\n{msg}",
            self._i18n.t("ok"),
            self._theme.palette,
            parent=self,
        ).exec()

    def set_palette(self, palette: ThemePalette) -> None:
        self._sidebar.set_palette(palette)
        self._sb_card.set_palette(palette)
        self._topbar.set_palette(palette)
        for btn, _k in self._nav_buttons.values():
            btn.set_palette(palette)

        self._brand_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {palette.text_primary};")
        self._brand_sub.setStyleSheet(f"font-size: 9px; font-weight: 600; color: {palette.text_muted}; letter-spacing: 0.6px;")
        self._sb_card_title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {palette.text_primary};")
        self._sb_card_body.setStyleSheet(f"font-size: 11px; color: {palette.text_secondary};")
        self._sb_card_star.setStyleSheet("font-size: 13px; color: #8A74C4;")

        self._home_screen.set_palette(palette)
        self._explore_screen.set_palette(palette)
        self._tests_screen.set_palette(palette)
        self._diary_screen.set_palette(palette)
        self._profile_screen.set_palette(palette)
        self._settings_screen.set_palette(palette)
        self._help_screen.set_palette(palette)

    def retranslate(self) -> None:
        t = self._i18n.t
        self._brand_sub.setText(t("app_tagline"))
        self._sb_card_title.setText(t("sidebar_card_title"))
        self._sb_card_body.setText(t("sidebar_card_body"))
        for btn, i18n_key in self._nav_buttons.values():
            btn.setText(t(i18n_key))
        self._topbar.retranslate()
        self._home_screen.retranslate()
        self._explore_screen.retranslate()
        self._tests_screen.retranslate()
        self._diary_screen.retranslate()
        self._profile_screen.retranslate()
        self._settings_screen.retranslate()
        self._help_screen.retranslate()


class AICompassWindow(QMainWindow):
    """Главное окно приложения AI Compass."""

    def __init__(self) -> None:
        super().__init__()
        self._db = DatabaseService()
        self._runner = DbTaskRunner(self)
        self._i18n = I18nManager("ru")
        self._theme = ThemeManager("light")
        self._active_token: str | None = None

        self.setWindowTitle("AI Compass")
        self.resize(1340, 840)
        self.setMinimumSize(1120, 720)

        self._backdrop = GlassBackdrop(self._theme.palette, self)
        self.setCentralWidget(self._backdrop)

        root = QVBoxLayout(self._backdrop)
        root.setContentsMargins(0, 0, 0, 0)

        self._root_stack = AnimatedStack(self._backdrop)
        root.addWidget(self._root_stack)

        self._auth_screen = AuthScreen(
            self._db, self._runner, self._i18n, self._theme.palette, self._root_stack
        )
        self._auth_screen.authenticated.connect(self._on_authenticated)

        self._workspace = MainWorkspace(
            self._db,
            self._runner,
            self._i18n,
            self._theme,
            on_logout=self._on_logout,
            parent=self._root_stack,
        )
        self._workspace.reducedMotionChanged.connect(self._root_stack.set_reduced_motion)

        self._root_stack.addWidget(self._auth_screen)
        self._root_stack.addWidget(self._workspace)

        self._i18n.languageChanged.connect(self._on_language_changed)
        self._theme.themeChanged.connect(self._on_theme_changed)

        init_reduced = detect_system_reduce_motion()
        set_global_reduced_motion(init_reduced)
        set_dialog_reduced_motion(init_reduced)
        self._root_stack.set_reduced_motion(init_reduced)

        self._apply_global_style()
        self._bootstrap()

    def _apply_global_style(self) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(self._theme.stylesheet())

    def _on_language_changed(self, _lang: str) -> None:
        self._auth_screen.retranslate()
        self._workspace.retranslate()

    def _on_theme_changed(self, palette: ThemePalette) -> None:
        self._apply_global_style()
        self._backdrop.set_palette(palette)
        self._auth_screen.set_palette(palette)
        self._workspace.set_palette(palette)

    def _bootstrap(self) -> None:
        """В фоне инициализирует таблицы БД и проверяет сохранённую сессию."""
        saved_token = load_local_session_token()

        def _init_and_restore() -> dict[str, Any] | None:
            self._db.ensure_schema()
            if saved_token:
                user = self._db.restore_session(saved_token)
                if user is not None:
                    return {"user": user, "token": saved_token}
            return None

        self._runner.run(
            _init_and_restore,
            on_success=self._on_bootstrap_done,
            on_error=self._on_bootstrap_error,
        )

    def _on_bootstrap_done(self, payload: dict[str, Any] | None) -> None:
        if payload is not None:
            self._on_authenticated(payload)
        else:
            self._root_stack.setCurrentWidget(self._auth_screen)

    def _on_bootstrap_error(self, err_msg: str) -> None:
        self._root_stack.setCurrentWidget(self._auth_screen)
        InfoDialog(
            self._i18n.t("db_error_title"),
            f"{self._i18n.t('db_error_hint')}\n\n{err_msg}",
            self._i18n.t("ok"),
            self._theme.palette,
            parent=self,
        ).exec()

    def _on_authenticated(self, payload: dict[str, Any]) -> None:
        user = payload["user"]
        self._active_token = payload.get("token") or load_local_session_token()

        lang = str(user.get("language", "ru"))
        theme_mode = str(user.get("theme_mode", "light"))
        self._i18n.set_language(lang)
        self._theme.set_mode(theme_mode)

        self._workspace.load_user(int(user["id"]))
        self._workspace.navigate("home")
        self._root_stack.switch_to(self._workspace)

    def _on_logout(self) -> None:
        token = self._active_token or load_local_session_token()
        clear_local_session_token()
        self._active_token = None
        if token:
            self._runner.run(self._db.logout_session, token)
        self._root_stack.switch_to(self._auth_screen)


def main() -> int:
    load_dotenv()
    app = QApplication(sys.argv)
    theme = ThemeManager("light")
    app.setFont(QFont(theme.font_family, 10))
    window = AICompassWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
