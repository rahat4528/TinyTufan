"""Application bootstrap tying together state, moods, voice, monitors, games, UI, and storage."""

from __future__ import annotations

import random
import sys
import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QCursor, QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from tufan import __app_name__, __version__
from tufan.app.autostart import migrate_legacy_autostart, set_start_with_windows
from tufan.app.hotkey import GlobalHotkeyManager
from tufan.app.logging_setup import install_crash_hooks
from tufan.app.single_instance import SingleInstanceGuard
from tufan.app.updater import UpdateCheckError, UpdateInfo, check_for_update
from tufan.features.assistant_commands import (
    SAFE_APP_ALLOWLIST,
    AssistantCommand,
    build_safe_search_url,
    reminder_due_iso,
)
from tufan.features.daily_summary import build_daily_summary, is_summary_due
from tufan.features.deadlines import check_deadline_nudges
from tufan.features.dnd import is_dnd_active
from tufan.features.reels import (
    build_reels_limit_line,
    build_reels_status_line,
    check_existing_reels_limit,
    increment_and_check_limit,
)
from tufan.features.scheduler import FeatureScheduler
from tufan.features.startup_briefing import (
    build_startup_briefing,
    consume_startup_briefing_mode,
    format_briefing_toast,
    send_windows_toast,
)
from tufan.features.study_mode import StudyModeController, WindowCandidate
from tufan.games.logic import CatchMeGame, dodge_position
from tufan.monitors.eye_tracker import IdleStareMonitor, WebcamEyeTracker, is_opencv_available
from tufan.monitors.system import read_active_process_name, read_battery_status
from tufan.monitors.window_tops import WindowWalker, list_visible_window_tops
from tufan.pet.dialogue import (
    BATTERY_FULL_LINES,
    BATTERY_LOW_LINES,
    EYE_BREAK_LINES,
    FEED_LINES,
    FOCUS_BREAK_LINES,
    FOCUS_START_LINES,
    FORGIVEN_LINES,
    PET_LINES,
    POSTURE_BREAK_LINES,
    UPSET_GAME_REFUSAL_LINES,
    UPSET_LINES,
    WATER_LINES,
    WINDOW_FALL_LINES,
    BilingualLine,
    pick_app_comment,
    pick_line,
    pick_mood_line,
    select_display_text,
)
from tufan.pet.edge_climb import EdgeClimber
from tufan.pet.moods import Mood, MoodEngine
from tufan.pet.occasions import greeting_mood_hint, pick_startup_greeting
from tufan.pet.physics import pick_screen_for_point
from tufan.pet.states import PetState
from tufan.storage.database import AppSettings, Reminder, Storage
from tufan.storage.migration import migrate_legacy_data
from tufan.ui.ai_chat_dialog import AiChatDialog
from tufan.ui.apology_dialog import ApologyDialog
from tufan.ui.camera_indicator import CameraIndicatorBar
from tufan.ui.deadlines_dialog import DeadlinesDialog
from tufan.ui.first_run_dialog import FirstRunDialog
from tufan.ui.friend_pet import FriendPetWindow
from tufan.ui.game_panels import CatchMeDialog, GuessNumberDialog, RpsDialog
from tufan.ui.pet_window import ROOSTER_SKIN_ID, PetWindow, collect_screen_rects
from tufan.ui.reels_dialog import ReelsDialog
from tufan.ui.settings_window import SettingsWindow
from tufan.ui.snooze_dialog import SnoozeDialog
from tufan.ui.speech_bubble import SpeechBubble
from tufan.ui.startup_briefing_dialog import StartupBriefingDialog
from tufan.ui.stats_dialog import StatsDialog
from tufan.ui.study_mode_ui import (
    StudyBarWindow,
    StudyLauncherDialog,
    confirm_exit_study_mode,
    format_elapsed,
    prompt_study_target_reached,
)
from tufan.ui.theme import bring_dialog_to_front
from tufan.ui.todo_dialog import TodoDialog
from tufan.ui.tray import TrayController
from tufan.voice.base import VoiceSettings
from tufan.voice.engine import VoiceEngine


def _to_voice_settings(s: AppSettings) -> VoiceSettings:
    return VoiceSettings(
        voice_enabled=s.voice_enabled,
        volume=s.voice_volume,
        rate=s.voice_rate,
        pitch=s.voice_pitch,
        muted=s.voice_muted,
        english_voice_enabled=s.english_voice_enabled,
        bangla_voice_enabled=s.bangla_voice_enabled,
        azure_speech_key=s.azure_speech_key,
        azure_speech_region=s.azure_speech_region,
    )


class _NoticeBridge(QObject):
    """Safely marshals background voice notices and crash alerts onto the Qt UI thread."""

    voice_notice = Signal(str, str)
    crash_notice = Signal(str, str)
    update_result = Signal(object, str, bool)  # (UpdateInfo | None, error_msg, manual)
    stare_alert = Signal(float)
    camera_status = Signal(str, bool)


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(__app_name__)
    app.setQuitOnLastWindowClosed(False)

    guard = SingleInstanceGuard(parent=app)
    if not guard.acquire():
        return 0

    notice_bridge = _NoticeBridge(app)
    notice_bridge.crash_notice.connect(
        lambda summary, log_file: QMessageBox.critical(
            None,
            "Tufan Error",
            f"Something went wrong:\n{summary}\n\nDetails were logged to:\n{log_file}",
        )
    )
    migrate_legacy_data()
    migrate_legacy_autostart()
    if sys.platform == "win32" and __import__("os").environ.get("QT_QPA_PLATFORM") != "offscreen":
        try:
            from tufan.features.reels_native_host import register_default_chrome_native_host

            register_default_chrome_native_host()
        except Exception:
            pass
    install_crash_hooks(
        on_error=lambda summary, path: notice_bridge.crash_notice.emit(summary, str(path))
    )
    storage = Storage()
    settings = storage.load_settings()
    voice = VoiceEngine(
        settings=_to_voice_settings(settings),
        error_notifier=lambda code, msg: notice_bridge.voice_notice.emit(code, msg),
    )
    scheduler = FeatureScheduler(settings=settings, clock=time.monotonic)
    mood_engine = MoodEngine(clock=time.monotonic, is_upset=settings.is_upset)
    walker = WindowWalker()
    climber = EdgeClimber()
    catch_game = CatchMeGame(target_catches=5)
    study_ctrl = StudyModeController()
    study_bar = StudyBarWindow(dark_mode=settings.dark_mode)
    study_saved: dict[str, bool] = {}
    rng = random.Random()

    window = PetWindow(mood_engine=mood_engine)
    window.set_language(settings.language)
    window.set_muted(settings.voice_muted)
    window.set_volume(settings.voice_volume)
    window.set_dnd(settings.dnd_enabled)
    window.set_reduced_motion(settings.reduced_motion)
    window.set_scale_percent(settings.pet_scale)
    window.set_skin(settings.skin)
    window.set_window_walking(settings.window_walking_enabled)
    window.set_edge_climb(settings.edge_climb_enabled)
    window.set_second_pet(settings.second_pet_enabled)
    friend = FriendPetWindow(primary_skin=settings.skin, primary_scale=settings.pet_scale)
    # Restore last saved position (clamped safely to active monitors).
    if settings.last_x >= 0 and settings.last_y >= 0:
        window.physics.x = float(settings.last_x)
        window.physics.y = float(settings.last_y)
        window.physics.ensure_on_screen()
        window.move(int(round(window.physics.x)), int(round(window.physics.y)))
    bubble = SpeechBubble(font_size=settings.bubble_font_size)
    tray = TrayController(parent=app)
    tray.set_dnd(settings.dnd_enabled)

    def toggle_visibility() -> None:
        if study_ctrl.active:
            refocus_study_pdf()
            return
        if window.isVisible():
            stop_catch()
            bubble.hide()
            window.hide()
        else:
            window.bring_to_front()

    hotkey_mgr = GlobalHotkeyManager(on_triggered=toggle_visibility, parent=app)
    app.installNativeEventFilter(hotkey_mgr)
    if settings.hotkey_enabled and settings.hotkey_combo.strip():
        hotkey_mgr.register(settings.hotkey_combo)
    cam_indicator = CameraIndicatorBar(dark_mode=settings.dark_mode)
    idle_stare_monitor = IdleStareMonitor(threshold_seconds=float(settings.eye_stare_seconds))
    eye_tracker = WebcamEyeTracker(
        threshold_seconds=float(settings.eye_stare_seconds),
        on_stare_alert=lambda secs: notice_bridge.stare_alert.emit(secs),
        on_status_changed=lambda status, active: notice_bridge.camera_status.emit(status, active),
    )
    if scheduler.restore_focus_state(settings.focus_phase_saved, settings.focus_end_iso):
        window.set_focus_active(scheduler.focus_phase == "focus")
        tray.set_focus_active(True)
    elif settings.focus_phase_saved or settings.focus_end_iso:
        settings.focus_phase_saved = ""
        settings.focus_end_iso = ""
        storage.save_settings(settings)
    if settings.click_through:
        window.set_click_through(True)
        friend.set_click_through(True)
        tray.set_click_through(True)

    open_dialogs: dict[str, QDialog] = {}

    def persist_upset(is_upset: bool) -> None:
        settings.is_upset = is_upset
        storage.save_settings(settings)

    held_reminders: list[Reminder] = []
    dnd_state: dict[str, bool] = {"active": is_dnd_active(settings)}

    def dnd_now() -> bool:
        return is_dnd_active(settings)

    def say(
        line: BilingualLine,
        blocked_terms: tuple[str, ...] = (),
        duration_ms: int = 5500,
        rooster_sound: str = "cluck",
    ) -> None:
        if dnd_now():
            return
        display_text = select_display_text(line, settings.language)
        if settings.skin == ROOSTER_SKIN_ID:
            # Rooster mode: use real WAV recordings (crow/cluck/alarm) instead of TTS, keeping bubbles.
            missing_msg = window.trigger_rooster_sound(rooster_sound)
            if missing_msg:
                # Append softly instead of clobbering the main message bubble.
                display_text = f"{display_text}\n({missing_msg})"
                duration_ms = max(duration_ms, 7000)
            bubble.show_message(display_text, window.frameGeometry(), duration_ms)
            return
        bubble.show_message(display_text, window.frameGeometry(), duration_ms)
        if settings.language in ("en", "both"):
            voice.speak(line.en, "en")
        if settings.language in ("bn", "both"):
            voice.speak(line.bn, "bn", blocked_terms=blocked_terms)

    def current_screen():
        screens = collect_screen_rects()
        if not screens:
            return None
        return pick_screen_for_point(
            window.physics.x + window.width() * 0.5,
            window.physics.y + window.height() * 0.5,
            screens,
        )

    def hop_random() -> None:
        scr = current_screen()
        if scr is None:
            return
        x = rng.uniform(scr.left + 20.0, max(scr.left + 20.0, scr.right - window.width() - 20.0))
        y = rng.uniform(scr.top + 20.0, max(scr.top + 20.0, scr.bottom - window.height() - 20.0))
        window.hop_to(x, y, smooth=True)

    def persist_focus_state() -> None:
        phase, end_iso = scheduler.export_focus_state()
        settings.focus_phase_saved = phase
        settings.focus_end_iso = end_iso
        storage.save_settings(settings)

    def stop_catch() -> None:
        catch_game.stop()
        catch_timer.stop()
        window.set_catch_active(False)

    def catch_tick() -> None:
        if not catch_game.active:
            catch_timer.stop()
            window.set_catch_active(False)
            return
        result = catch_game.tick(0.1)
        dlg = open_dialogs.get("catch")
        if result == "lost":
            stop_catch()
            if isinstance(dlg, CatchMeDialog):
                dlg.refresh_status()
            say(BilingualLine("Time's up! I escaped this round.", "সময় শেষ! এই রাউন্ডে আমি বেঁচে গেলাম।"))
            return
        scr = current_screen()
        if scr is not None:
            cursor = QCursor.pos()
            new_pos = dodge_position(
                window.physics.x,
                window.physics.y,
                float(window.width()),
                float(window.height()),
                float(cursor.x()),
                float(cursor.y()),
                scr,
                rng=rng,
            )
            if new_pos is not None:
                window.hop_to(new_pos[0], new_pos[1], smooth=True)
        if isinstance(dlg, CatchMeDialog):
            dlg.refresh_status()

    catch_timer = QTimer(app)
    catch_timer.setInterval(100)
    catch_timer.timeout.connect(catch_tick)

    def advance_or_complete(reminder: Reminder) -> None:
        if reminder.recurrence == "daily":
            storage.advance_daily_reminder(reminder.id)
        elif reminder.recurrence == "weekly":
            storage.advance_weekly_reminder(reminder.id)
        else:
            storage.mark_reminder_completed(reminder.id)

    reminder_queue: list[Reminder] = []
    active_reminder_dlg: dict[str, SnoozeDialog | None] = {"dlg": None}

    def show_next_reminder() -> None:
        if active_reminder_dlg["dlg"] is not None or not reminder_queue:
            return
        reminder = reminder_queue.pop(0)
        say(BilingualLine(f"Reminder: {reminder.text}", f"মনে করিয়ে দিচ্ছি: {reminder.text}"))
        dlg = SnoozeDialog(reminder.text, window, dark_mode=settings.dark_mode)
        active_reminder_dlg["dlg"] = dlg

        def on_snoozed(mins: int, rid: int = reminder.id) -> None:
            storage.snooze_reminder(rid, mins)
            say(BilingualLine(f"Snoozed for {mins} min.", f"{mins} মিনিটের জন্য স্নুজ করা হলো।"), duration_ms=3500)

        def on_done(r: Reminder = reminder) -> None:
            advance_or_complete(r)

        def on_finished(_result: int, r: Reminder = reminder, d: SnoozeDialog = dlg) -> None:
            if not d.acted:
                storage.snooze_reminder(r.id, 10)
                say(BilingualLine("Dismissed — snoozed for 10 min.", "বন্ধ করা হলো — ১০ মিনিট পর আবার মনে করাবো।"), duration_ms=4000)
            active_reminder_dlg["dlg"] = None
            QTimer.singleShot(250, show_next_reminder)

        dlg.snoozed.connect(on_snoozed)
        dlg.completed.connect(on_done)
        dlg.finished.connect(on_finished)
        dlg.show_on_top()

    def flush_held_reminders() -> None:
        if dnd_now() or study_ctrl.active or not held_reminders:
            return
        pending = list(held_reminders)
        held_reminders.clear()
        for r in pending:
            if r.id not in {q.id for q in reminder_queue}:
                reminder_queue.append(r)
        show_next_reminder()

    def prompt_reminder(reminder: Reminder) -> None:
        if reminder.id in {r.id for r in reminder_queue}:
            return
        if dnd_now() or study_ctrl.active:
            if reminder.id not in {r.id for r in held_reminders}:
                held_reminders.append(reminder)
            return
        # Temporarily hold off duplicate polling while dialog is open.
        storage.snooze_reminder(reminder.id, 10)
        reminder_queue.append(reminder)
        show_next_reminder()

    def walk_tick() -> None:
        if study_ctrl.active or catch_game.active or window.physics.state != PetState.PERCHED:
            walker.detach()
            climber.detach()
            window.set_climb_tilt(0.0)
            return
        scr = current_screen()
        if scr is None:
            return
        if settings.edge_climb_enabled:
            climb = climber.step(
                0.05,
                window.physics.x,
                window.physics.y,
                float(window.width()),
                float(window.height()),
                window.physics.foot_padding,
                scr,
            )
            if climb.active:
                walker.detach()
                window.physics.x = climb.x
                window.physics.y = climb.y
                window.set_climb_tilt(climb.tilt_deg)
                window.move(int(round(climb.x)), int(round(climb.y)))
                return
            window.set_climb_tilt(0.0)
        else:
            climber.detach()
            window.set_climb_tilt(0.0)

        if not settings.window_walking_enabled:
            walker.detach()
            return
        windows = list_visible_window_tops(ignore_hwnd=int(window.winId()))
        res = walker.step(
            0.05,
            window.physics.x,
            window.physics.y,
            float(window.width()),
            float(window.height()),
            window.physics.foot_padding,
            windows,
            scr,
        )
        if res.event == "lost_window":
            window.physics.drop_to_taskbar()
            say(pick_line(WINDOW_FALL_LINES, rng))
        elif res.active:
            window.physics.x = res.x
            window.physics.y = res.y
            window.move(int(round(res.x)), int(round(res.y)))

    walk_timer = QTimer(app)
    walk_timer.setInterval(50)
    walk_timer.timeout.connect(walk_tick)

    def sync_walk_timer() -> None:
        if settings.window_walking_enabled or settings.edge_climb_enabled:
            if not walk_timer.isActive():
                walk_timer.start()
        elif walk_timer.isActive():
            walk_timer.stop()

    def _raise_if_open(key: str) -> bool:
        existing = open_dialogs.get(key)
        if existing is not None and existing.isVisible():
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return True
        return False

    def open_game(kind: str) -> None:
        if study_ctrl.active:
            return
        if not mood_engine.can_play_games:
            say(pick_line(UPSET_GAME_REFUSAL_LINES, rng))
            return
        mood_engine.record_interaction()
        if _raise_if_open(kind):
            return
        if kind == "rps":
            dlg = RpsDialog(window, dark_mode=settings.dark_mode)
            dlg.message_emitted.connect(lambda en, bn: say(BilingualLine(en, bn)))
            open_dialogs["rps"] = dlg
            bring_dialog_to_front(dlg)
        elif kind == "guess":
            dlg = GuessNumberDialog(window, dark_mode=settings.dark_mode)
            dlg.message_emitted.connect(lambda en, bn: say(BilingualLine(en, bn)))
            open_dialogs["guess"] = dlg
            bring_dialog_to_front(dlg)
        elif kind == "catch":
            dlg = CatchMeDialog(catch_game, window, dark_mode=settings.dark_mode)

            def start_catch() -> None:
                if not mood_engine.can_play_games:
                    say(pick_line(UPSET_GAME_REFUSAL_LINES, rng))
                    return
                catch_game.start()
                catch_timer.start()
                window.set_catch_active(True)
                mood_engine.trigger_excited()
                hop_random()
                say(BilingualLine("Try to catch me!", "আমাকে ধরার চেষ্টা করো!"))

            dlg.start_requested.connect(start_catch)
            dlg.stop_requested.connect(stop_catch)
            dlg.finished.connect(stop_catch)
            open_dialogs["catch"] = dlg
            bring_dialog_to_front(dlg)

    def open_todo() -> None:
        if study_ctrl.active:
            return
        if _raise_if_open("todo"):
            return
        dlg = TodoDialog(storage, settings.todo_nudges_enabled, window, dark_mode=settings.dark_mode)

        def on_nudge(enabled: bool) -> None:
            settings.todo_nudges_enabled = bool(enabled)
            storage.save_settings(settings)
            scheduler.update_settings(settings)

        dlg.nudges_toggled.connect(on_nudge)
        open_dialogs["todo"] = dlg
        bring_dialog_to_front(dlg)

    def open_stats() -> None:
        if study_ctrl.active:
            return
        if _raise_if_open("stats"):
            dlg = open_dialogs["stats"]
            if isinstance(dlg, StatsDialog):
                dlg.refresh()
            return
        dlg = StatsDialog(storage, window, dark_mode=settings.dark_mode)
        open_dialogs["stats"] = dlg
        bring_dialog_to_front(dlg)

    def open_reels() -> None:
        if study_ctrl.active:
            return
        hint = settings.reels_hotkey_combo if settings.reels_hotkey_enabled else ""
        if _raise_if_open("reels"):
            dlg = open_dialogs["reels"]
            if isinstance(dlg, ReelsDialog):
                dlg.set_daily_limit(settings.reels_daily_limit)
            return
        dlg = ReelsDialog(
            storage,
            daily_limit=settings.reels_daily_limit,
            hotkey_hint=hint,
            paused=settings.reels_paused,
            parent=window,
            dark_mode=settings.dark_mode,
        )

        def on_reels_pause(paused: bool) -> None:
            settings.reels_paused = bool(paused)
            storage.save_settings(settings)

        dlg.pause_toggled.connect(on_reels_pause)
        open_dialogs["reels"] = dlg
        bring_dialog_to_front(dlg)

    def on_reels_increment() -> None:
        if study_ctrl.active or not settings.reels_counter_enabled:
            return
        count, hit_limit = increment_and_check_limit(storage, settings, source="phone")
        total, pc, phone = storage.get_reels_breakdown()
        connected = storage.is_reels_extension_connected()
        reels_dlg = open_dialogs.get("reels")
        if isinstance(reels_dlg, ReelsDialog) and reels_dlg.isVisible():
            reels_dlg.refresh()
        if hit_limit:
            say(build_reels_limit_line(count, settings.reels_daily_limit), duration_ms=7000, rooster_sound="cluck")
        else:
            say(
                build_reels_status_line(total, settings.reels_daily_limit, pc, phone, connected=connected),
                duration_ms=4000,
            )

    def sync_reels_hotkey(notify_on_fail: bool = False) -> None:
        if settings.reels_counter_enabled and settings.reels_hotkey_enabled and settings.reels_hotkey_combo.strip():
            ok, msg = hotkey_mgr.register_secondary(settings.reels_hotkey_combo, on_reels_increment)
            if not ok and notify_on_fail:
                QMessageBox.information(window, "Reels Shortcut Notice", msg)
        else:
            hotkey_mgr.unregister_secondary()

    def sync_eye_tracker(notify_on_fail: bool = False) -> None:
        eye_tracker.set_threshold(float(settings.eye_stare_seconds))
        idle_stare_monitor.set_threshold(float(settings.eye_stare_seconds))
        if settings.eye_tracking_enabled:
            if not is_opencv_available():
                eye_tracker.stop()
                cam_indicator.hide()
                return
            ok, msg = eye_tracker.start()
            if not ok and notify_on_fail:
                QMessageBox.information(window, "Screen-Staring Monitor", msg)
        else:
            eye_tracker.stop()
            idle_stare_monitor.reset()
            cam_indicator.hide()

    def on_camera_status(_status: str, active: bool) -> None:
        if active and settings.eye_tracking_enabled:
            cam_indicator.place_top_right()
            cam_indicator.show()
        else:
            cam_indicator.hide()

    def turn_off_eye_tracking_one_click() -> None:
        settings.eye_tracking_enabled = False
        storage.save_settings(settings)
        sync_eye_tracker(notify_on_fail=False)

    cam_indicator.turn_off_requested.connect(turn_off_eye_tracking_one_click)
    notice_bridge.camera_status.connect(on_camera_status)

    def on_stare_alert(secs: float) -> None:
        if not settings.eye_tracking_enabled or dnd_now():
            return
        if study_ctrl.active and settings.study_silence_health_breaks:
            return
        # Merge with scheduled eye breaks so reminders never double up.
        scheduler.notify_eye_break_sent()
        mins = max(1, int(round(secs / 60.0))) if secs >= 90 else 0
        span_en = f"{mins} min" if mins else f"{int(round(secs))}s"
        span_bn = f"{mins} মিনিট" if mins else f"{int(round(secs))} সেকেন্ড"
        say(
            BilingualLine(
                f"You've been facing the screen for {span_en}. Look 20 ft away for 20 seconds!",
                f"তুমি টানা {span_bn} স্ক্রিনের দিকে তাকিয়ে আছো। ২০ সেকেন্ড দূরে তাকাও!",
            ),
            duration_ms=7000,
        )

    notice_bridge.stare_alert.connect(on_stare_alert)
    sync_reels_hotkey(notify_on_fail=False)
    sync_eye_tracker(notify_on_fail=False)

    def show_daily_summary(manual: bool = False) -> None:
        if study_ctrl.active:
            return
        line = build_daily_summary(storage)
        if manual:
            bubble.show_message(select_display_text(line, settings.language), window.frameGeometry(), 8500)
        else:
            say(line, duration_ms=8500)

    def open_deadlines() -> None:
        if study_ctrl.active:
            return
        if _raise_if_open("deadlines"):
            dlg = open_dialogs["deadlines"]
            if isinstance(dlg, DeadlinesDialog):
                dlg.refresh()
            return
        dlg = DeadlinesDialog(storage, window, dark_mode=settings.dark_mode)
        open_dialogs["deadlines"] = dlg
        bring_dialog_to_front(dlg)

    def on_feed() -> None:
        if study_ctrl.active:
            return
        mood_engine.record_interaction()
        window.animator.trigger_feed()
        mood_engine.trigger_happy()
        say(pick_line(FEED_LINES, rng))

    def on_pet() -> None:
        if study_ctrl.active:
            return
        mood_engine.record_interaction()
        window.animator.trigger_pet()
        mood_engine.trigger_happy()
        say(pick_line(PET_LINES, rng))

    def execute_ai_action(action: str) -> None:
        if action == "start_focus" and scheduler.focus_phase is None:
            toggle_focus()
        elif action == "stop_focus" and scheduler.focus_phase is not None:
            toggle_focus()
        elif action == "feed":
            mood_engine.record_interaction()
            window.animator.trigger_feed()
            mood_engine.trigger_happy()
        elif action == "pet":
            mood_engine.record_interaction()
            window.animator.trigger_pet()
            mood_engine.trigger_happy()
        elif action == "play_rps":
            open_game("rps")
        elif action == "play_guess":
            open_game("guess")
        elif action == "play_catch":
            open_game("catch")
        elif action == "open_reminders":
            open_settings(reminders_tab=True)
        elif action == "open_todo":
            open_todo()
        elif action == "open_stats":
            open_stats()
        elif action == "say_sorry":
            window.accept_apology()
        elif action == "dnd_on":
            set_dnd(True)
        elif action == "dnd_off":
            set_dnd(False)
        elif action == "tell_time_date":
            execute_local_command(AssistantCommand("tell_time_date"))
        elif action == "read_tasks":
            execute_local_command(AssistantCommand("read_tasks"))
        elif action == "read_reels":
            execute_local_command(AssistantCommand("read_reels"))

    def execute_local_command(cmd: AssistantCommand) -> str:
        """Execute a strictly allowlisted Cortana-style command with confirmation for destructive actions."""
        import subprocess as _sp
        from datetime import datetime as _dt

        reply = ""
        if cmd.kind == "tell_time_date":
            now_dt = _dt.now()
            reply = now_dt.strftime("It's %I:%M %p on %A, %B %d, %Y.")
        elif cmd.kind == "read_tasks":
            open_items = storage.list_todos(include_completed=False)
            if not open_items:
                reply = "You have no open tasks right now!"
            else:
                preview = ", ".join(t.text for t in open_items[:4])
                reply = f"You have {len(open_items)} open task(s): {preview}"
        elif cmd.kind == "read_reels":
            total, pc, phone = storage.get_reels_breakdown()
            conn = storage.is_reels_extension_connected()
            pc_txt = str(pc) if (conn or pc > 0) else "not connected"
            reply = f"Reels today: {total} total (PC: {pc_txt}, Phone: {phone})."
        elif cmd.kind == "start_focus":
            if scheduler.focus_phase is None:
                toggle_focus()
            reply = "Focus timer is running!"
        elif cmd.kind == "stop_focus":
            if scheduler.focus_phase is not None:
                toggle_focus()
            reply = "Focus timer stopped."
        elif cmd.kind == "dnd_on":
            set_dnd(True)
            reply = "Do Not Disturb turned ON."
        elif cmd.kind == "dnd_off":
            set_dnd(False)
            reply = "Do Not Disturb turned OFF."
        elif cmd.kind == "set_timer":
            due_iso = reminder_due_iso(cmd.seconds)
            storage.add_reminder(f"Timer done ({cmd.arg})", due_iso)
            reply = f"Timer set for {cmd.arg}."
        elif cmd.kind == "set_reminder":
            due_iso = reminder_due_iso(cmd.seconds)
            storage.add_reminder(cmd.arg, due_iso)
            reply = f"Reminder saved: '{cmd.arg}'."
        elif cmd.kind == "search_web":
            QDesktopServices.openUrl(QUrl(build_safe_search_url(cmd.arg)))
            reply = f"Searching the web for '{cmd.arg}'."
        elif cmd.kind == "open_app":
            exe_tuple = SAFE_APP_ALLOWLIST.get(cmd.arg)
            if exe_tuple:
                target = exe_tuple[0]
                if target.startswith("ms-settings:"):
                    QDesktopServices.openUrl(QUrl(target))
                else:
                    try:
                        _sp.Popen([target], shell=False)
                    except OSError:
                        reply = f"Could not open {cmd.arg} on this PC."
                    else:
                        reply = f"Opening {cmd.arg}."
            else:
                reply = "That app is not in the safe allowlist."
        elif cmd.kind == "open_blocked":
            allowed = ", ".join(sorted(SAFE_APP_ALLOWLIST))
            reply = f"'{cmd.arg}' is not allowlisted. Allowed apps: {allowed}."
        elif cmd.kind == "clear_done_todos":
            ans = QMessageBox.question(
                window,
                "Confirm Clear Completed Tasks",
                "Delete all completed tasks from your To-Do list?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                for _t in storage.list_todos(include_completed=True):
                    if _t.completed:
                        storage.delete_todo(_t.id)
                reply = "Completed tasks cleared."
            else:
                reply = "Cancelled — tasks kept."
        elif cmd.kind == "quit_app":
            ans = QMessageBox.question(
                window,
                "Confirm Quit Tufan",
                "Close Tufan now?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                QTimer.singleShot(50, quit_app)
                reply = "Closing Tufan..."
            else:
                reply = "Cancelled — staying right here!"

        if reply:
            say(BilingualLine(reply, reply), duration_ms=6500, rooster_sound="cluck")
            chat_dlg = open_dialogs.get("ai_chat")
            if isinstance(chat_dlg, AiChatDialog) and chat_dlg.isVisible():
                chat_dlg.append_assistant_reply(reply)
        return reply

    def open_ai_chat() -> None:
        if study_ctrl.active:
            return
        existing = open_dialogs.get("ai_chat")
        if isinstance(existing, AiChatDialog) and existing.isVisible():
            existing.update_config(
                settings.gemini_api_key,
                settings.gemini_model,
                settings.language,
                settings.ai_chat_enabled,
            )
            existing.raise_()
            existing.activateWindow()
            return
        dlg = AiChatDialog(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            language=settings.language,
            enabled=settings.ai_chat_enabled,
            dark_mode=settings.dark_mode,
            parent=window,
        )

        def on_reply(text: str, action: str) -> None:
            # Respect Do Not Disturb and rooster audio routing cleanly.
            say(BilingualLine(text, text), duration_ms=6500, rooster_sound="cluck")
            execute_ai_action(action)

        dlg.reply_received.connect(on_reply)
        dlg.local_command_requested.connect(execute_local_command)
        open_dialogs["ai_chat"] = dlg
        bring_dialog_to_front(dlg)

    def on_pet_clicked() -> None:
        mood_engine.record_interaction()
        if not catch_game.active:
            return
        won = catch_game.record_catch()
        dlg = open_dialogs.get("catch")
        if won:
            stop_catch()
            mood_engine.trigger_happy()
            if isinstance(dlg, CatchMeDialog):
                dlg.refresh_status("You caught me! Great reflexes!")
            say(BilingualLine("You caught me! Great reflexes!", "ধরে ফেলেছো! দারুণ রিফ্লেক্স!"))
        else:
            if isinstance(dlg, CatchMeDialog):
                dlg.refresh_status()
            hop_random()

    def on_mood_selected(mood: Mood) -> None:
        if study_ctrl.active:
            return
        mood_engine.force_mood(mood)
        persist_upset(mood == Mood.UPSET)
        window.physics.mood = mood
        window.animator.mood = mood
        window.update()
        say(pick_mood_line(mood, rng))

    def toggle_focus() -> None:
        if study_ctrl.active:
            return
        if scheduler.focus_phase is None:
            scheduler.start_focus()
            persist_focus_state()
            window.set_focus_active(True)
            tray.set_focus_active(True)
            say(pick_line(FOCUS_START_LINES, rng))
        else:
            scheduler.stop_focus()
            persist_focus_state()
            window.set_focus_active(False)
            tray.set_focus_active(False)
            say(BilingualLine("Focus timer stopped.", "ফোকাস টাইমার বন্ধ করা হলো।"))

    def set_click_through(enabled: bool) -> None:
        settings.click_through = bool(enabled)
        storage.save_settings(settings)
        window.set_click_through(settings.click_through)
        friend.set_click_through(settings.click_through)
        tray.set_click_through(settings.click_through)

    def set_window_walking(enabled: bool) -> None:
        settings.window_walking_enabled = bool(enabled)
        storage.save_settings(settings)
        window.set_window_walking(settings.window_walking_enabled)
        if not settings.window_walking_enabled:
            walker.detach()
        sync_walk_timer()

    def set_edge_climb(enabled: bool) -> None:
        settings.edge_climb_enabled = bool(enabled)
        storage.save_settings(settings)
        window.set_edge_climb(settings.edge_climb_enabled)
        if not settings.edge_climb_enabled:
            climber.detach()
            window.set_climb_tilt(0.0)
        sync_walk_timer()

    def set_second_pet(enabled: bool) -> None:
        settings.second_pet_enabled = bool(enabled)
        storage.save_settings(settings)
        window.set_second_pet(settings.second_pet_enabled)
        if settings.second_pet_enabled:
            friend.set_primary_skin(settings.skin)
            friend.set_primary_scale(settings.pet_scale)
            friend.set_click_through(settings.click_through)
            friend.place_beside(window.physics.x, window.physics.y, float(window.width()), float(window.height()))
            friend.start()
        else:
            friend.stop()

    def set_skin(skin_id: str) -> None:
        settings.skin = skin_id
        storage.save_settings(settings)
        window.set_skin(skin_id)
        friend.set_primary_skin(skin_id)

    def run_update_check(cfg: AppSettings, manual: bool = False) -> None:
        def _worker() -> None:
            try:
                info = check_for_update(
                    current_version=__version__,
                    github_token=cfg.update_github_token,
                    manifest_url=cfg.update_manifest_url,
                )
                notice_bridge.update_result.emit(info, "", manual)
            except UpdateCheckError as exc:
                notice_bridge.update_result.emit(None, str(exc), manual)

        threading.Thread(target=_worker, name="tufan-update-check", daemon=True).start()

    def show_first_run_guide() -> None:
        dlg = FirstRunDialog(window, dark_mode=settings.dark_mode)
        bring_dialog_to_front(dlg)
        dlg.exec()

    def reset_pet_position() -> None:
        window.place_default()
        window.bring_to_front()
        settings.last_x = -1
        settings.last_y = -1
        storage.save_settings(settings)

    def open_settings(reminders_tab: bool = False) -> None:
        if study_ctrl.active:
            return
        existing = open_dialogs.get("settings")
        if isinstance(existing, SettingsWindow) and existing.isVisible():
            if reminders_tab:
                existing.open_reminders_tab()
            existing.raise_()
            existing.activateWindow()
            return
        dlg = SettingsWindow(storage, settings, window)
        if reminders_tab:
            dlg.open_reminders_tab()

        def on_saved(updated: AppSettings) -> None:
            nonlocal settings
            old_autostart = settings.start_with_windows
            updated.is_upset = mood_engine.is_upset
            settings = updated
            storage.save_settings(settings)
            window.set_language(updated.language)
            window.set_muted(updated.voice_muted)
            window.set_volume(updated.voice_volume)
            window.set_dnd(updated.dnd_enabled)
            window.set_reduced_motion(updated.reduced_motion)
            tray.set_dnd(updated.dnd_enabled)
            window.set_scale_percent(updated.pet_scale)
            bubble.set_font_size(updated.bubble_font_size)
            if updated.hotkey_enabled and updated.hotkey_combo.strip():
                ok, msg = hotkey_mgr.register(updated.hotkey_combo)
                if not ok:
                    QMessageBox.information(window, "Shortcut Notice", msg)
            else:
                hotkey_mgr.unregister_primary()
            sync_reels_hotkey(notify_on_fail=True)
            sync_eye_tracker(notify_on_fail=True)
            reels_dlg = open_dialogs.get("reels")
            if isinstance(reels_dlg, ReelsDialog) and reels_dlg.isVisible():
                reels_dlg.set_daily_limit(updated.reels_daily_limit)
            window.set_skin(updated.skin)
            friend.set_primary_skin(updated.skin)
            friend.set_primary_scale(updated.pet_scale)
            window.set_click_through(updated.click_through)
            friend.set_click_through(updated.click_through)
            tray.set_click_through(updated.click_through)
            window.set_window_walking(updated.window_walking_enabled)
            if not updated.window_walking_enabled:
                walker.detach()
            window.set_edge_climb(updated.edge_climb_enabled)
            if not updated.edge_climb_enabled:
                climber.detach()
                window.set_climb_tilt(0.0)
            sync_walk_timer()
            set_second_pet(updated.second_pet_enabled)
            chat_dlg = open_dialogs.get("ai_chat")
            if isinstance(chat_dlg, AiChatDialog):
                chat_dlg.update_config(
                    updated.gemini_api_key,
                    updated.gemini_model,
                    updated.language,
                    updated.ai_chat_enabled,
                )
            if storage.has_unprotected_secrets() and not dnd_now():
                bubble.show_message(
                    "Warning: DPAPI encryption was unavailable; your API key was saved with a 'plain:' marker.",
                    window.frameGeometry(),
                    8500,
                )
            scheduler.update_settings(updated)
            voice.update_settings(_to_voice_settings(updated))
            if updated.start_with_windows != old_autostart:
                set_start_with_windows(updated.start_with_windows)

        def on_test_voice(lang: str, preview_cfg: AppSettings) -> None:
            voice.update_settings(_to_voice_settings(preview_cfg))
            if lang == "en":
                voice.speak("Hey! This is Tufan speaking in English.", "en")
            else:
                voice.speak("হ্যালো! আমি তুফান, বাংলায় কথা বলছি।", "bn")

        def on_restored() -> None:
            nonlocal settings
            settings = storage.load_settings()
            scheduler.update_settings(settings)
            window.set_dnd(settings.dnd_enabled)
            window.set_reduced_motion(settings.reduced_motion)
            tray.set_dnd(settings.dnd_enabled)
            stats_dlg = open_dialogs.get("stats")
            if isinstance(stats_dlg, StatsDialog) and stats_dlg.isVisible():
                stats_dlg.refresh()
            dl_dlg = open_dialogs.get("deadlines")
            if isinstance(dl_dlg, DeadlinesDialog) and dl_dlg.isVisible():
                dl_dlg.refresh()
            reels_dlg = open_dialogs.get("reels")
            if isinstance(reels_dlg, ReelsDialog) and reels_dlg.isVisible():
                reels_dlg.set_daily_limit(settings.reels_daily_limit)
            sync_reels_hotkey(notify_on_fail=False)
            sync_eye_tracker(notify_on_fail=False)

        dlg.settings_saved.connect(on_saved)
        dlg.backup_restored.connect(on_restored)
        dlg.guide_requested.connect(show_first_run_guide)
        dlg.test_voice_requested.connect(on_test_voice)
        dlg.check_updates_requested.connect(lambda preview_cfg: run_update_check(preview_cfg, manual=True))
        open_dialogs["settings"] = dlg
        bring_dialog_to_front(dlg)

    def set_language(lang: str) -> None:
        settings.language = lang
        storage.save_settings(settings)
        window.set_language(lang)

    def set_dnd(enabled: bool) -> None:
        settings.dnd_enabled = bool(enabled)
        storage.save_settings(settings)
        window.set_dnd(settings.dnd_enabled)
        tray.set_dnd(settings.dnd_enabled)
        now_active = dnd_now()
        if now_active:
            bubble.hide()
            voice.update_settings(_to_voice_settings(settings))
        elif dnd_state["active"]:
            QTimer.singleShot(250, flush_held_reminders)
        dnd_state["active"] = now_active

    def set_muted(muted: bool) -> None:
        settings.voice_muted = bool(muted)
        storage.save_settings(settings)
        window.set_muted(settings.voice_muted)
        voice.update_settings(_to_voice_settings(settings))

    def open_apology_dialog() -> None:
        if study_ctrl.active:
            return
        from PySide6.QtCore import Qt

        dlg = ApologyDialog(window, dark_mode=settings.dark_mode)
        dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            window.accept_apology()

    # --- Dedicated Study Mode (external PDF reader focus guard) ---
    study_timer = QTimer(app)
    study_timer.setInterval(300)
    study_elapsed_timer = QTimer(app)
    study_elapsed_timer.setInterval(1000)

    def _update_study_bar() -> None:
        if not study_ctrl.active:
            return
        study_bar.set_elapsed(
            study_ctrl.elapsed_seconds(),
            study_ctrl.refocus_count,
            remaining_seconds=study_ctrl.remaining_seconds(),
        )
        if study_ctrl.poll_target_reached():
            target_mins = study_ctrl.target_duration_minutes
            study_ctrl.allow_own_dialog(True)
            try:
                choice = prompt_study_target_reached(
                    study_bar,
                    target_mins,
                    dark_mode=settings.dark_mode,
                    can_extend=study_ctrl.can_extend_target(),
                )
            finally:
                study_ctrl.allow_own_dialog(False)
            if choice == "exit":
                _complete_exit_study_mode()
            elif choice == "extend" and study_ctrl.extend_target_minutes(15):
                study_bar.set_elapsed(
                    study_ctrl.elapsed_seconds(),
                    study_ctrl.refocus_count,
                    remaining_seconds=study_ctrl.remaining_seconds(),
                )
            else:
                study_ctrl.clear_target_duration()
                study_bar.set_elapsed(study_ctrl.elapsed_seconds(), study_ctrl.refocus_count)

    def _prompt_study_reattach() -> None:
        study_ctrl.allow_own_dialog(True)
        try:
            dlg = StudyLauncherDialog(
                study_ctrl,
                last_pdf_path=settings.study_last_pdf_path,
                last_reader_exe=settings.study_reader_exe,
                dark_mode=settings.dark_mode,
                reattach_only_notice=True,
                parent=study_bar,
            )
            dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_result is not None:
                res = dlg.selected_result
                if res[0] == "file":
                    pdf_p, reader_p = str(res[1]), str(res[2])
                    try:
                        target = study_ctrl.switch_to_file(pdf_p, reader_exe=reader_p or None)
                        settings.study_last_pdf_path = pdf_p
                        settings.study_reader_exe = reader_p
                        storage.save_settings(settings)
                        study_bar.set_target_name(target.display_name)
                        study_bar.show_status_hint("")
                    except Exception as exc:
                        QMessageBox.warning(study_bar, "Study Mode", str(exc))
                elif res[0] == "window" and isinstance(res[1], WindowCandidate):
                    study_ctrl.reattach_window(res[1])
                    study_bar.set_target_name(study_ctrl.target.display_name if study_ctrl.target else "PDF")
                    study_bar.show_status_hint("")
            else:
                study_bar.show_status_hint("PDF closed — click Bring PDF to Front or Exit")
        finally:
            study_ctrl.allow_own_dialog(False)

    def refocus_study_pdf() -> None:
        if not study_ctrl.active:
            return
        if not study_ctrl.refocus_now():
            if study_ctrl.target and study_ctrl.target.pdf_path:
                study_ctrl.reopen_target_pdf()
                study_bar.show_status_hint("Reopening PDF...")
            else:
                _prompt_study_reattach()
        _update_study_bar()

    def study_guard_tick() -> None:
        action = study_ctrl.evaluate_tick()
        if action.kind == "refocus":
            study_ctrl.refocus_now()
            _update_study_bar()
        elif action.kind == "reopen_pdf":
            study_bar.show_status_hint("Keeping PDF open...")
            study_ctrl.reopen_target_pdf()
        elif action.kind == "prompt_reattach":
            if action.reason == "reopen_limit":
                study_bar.show_status_hint("Reader closed repeatedly — pick a valid PDF or Exit")
            _prompt_study_reattach()

    study_timer.timeout.connect(study_guard_tick)
    study_elapsed_timer.timeout.connect(_update_study_bar)

    def start_study_mode() -> None:
        if study_ctrl.active:
            refocus_study_pdf()
            return
        dlg = StudyLauncherDialog(
            study_ctrl,
            last_pdf_path=settings.study_last_pdf_path,
            last_reader_exe=settings.study_reader_exe,
            default_duration_minutes=settings.study_default_minutes,
            dark_mode=settings.dark_mode,
            parent=window,
        )
        bring_dialog_to_front(dlg)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.selected_result is None:
            return
        res = dlg.selected_result
        try:
            if res[0] == "file":
                pdf_p, reader_p = str(res[1]), str(res[2])
                dur_m = int(res[3]) if len(res) > 3 else 0
                target = study_ctrl.start_with_file(
                    pdf_p, reader_exe=reader_p or None, duration_minutes=dur_m
                )
                settings.study_last_pdf_path = pdf_p
                settings.study_reader_exe = reader_p
                settings.study_default_minutes = dur_m
                storage.save_settings(settings)
            elif res[0] == "window" and isinstance(res[1], WindowCandidate):
                dur_m = int(res[2]) if len(res) > 2 else 0
                target = study_ctrl.start_with_window(res[1], duration_minutes=dur_m)
                settings.study_default_minutes = dur_m
                storage.save_settings(settings)
            else:
                return
        except Exception as exc:
            QMessageBox.warning(window, "Could Not Start Study Mode", str(exc))
            return

        # Close distracting dialogs & save temporary state without touching user settings on disk.
        stop_catch()
        for key, open_dlg in list(open_dialogs.items()):
            try:
                open_dlg.close()
            except Exception:
                pass
            open_dialogs.pop(key, None)

        study_saved.clear()
        study_saved["second_pet"] = settings.second_pet_enabled
        study_saved["click_through"] = settings.click_through
        study_saved["was_upset"] = mood_engine.is_upset
        if study_saved["second_pet"]:
            friend.stop()
        if study_saved["click_through"]:
            window.set_click_through(False)
        walker.detach()
        climber.detach()
        window.set_climb_tilt(0.0)

        window.set_study_mode(True)
        tray.set_study_mode(True)
        window.bring_to_front()
        study_bar.apply_theme(settings.dark_mode)
        study_bar.set_locked(True)
        study_bar.set_target_name(target.display_name)
        study_bar.set_elapsed(0.0, 0, remaining_seconds=study_ctrl.remaining_seconds())
        study_bar.place_top_center()
        study_bar.show()
        study_bar.raise_()

        study_timer.start()
        study_elapsed_timer.start()
        say(
            BilingualLine(
                f"Study Mode ON — locked to {target.display_name}. I'll stay quiet and remind you about breaks!",
                f"স্টাডি মোড চালু — {target.display_name} ফোকাসে থাকবে। আমি চুপচাপ পাশে থাকবো আর ব্রেক মনে করিয়ে দেবো!",
            ),
            duration_ms=5000,
        )

    def request_exit_study_mode() -> None:
        if not study_ctrl.active:
            return
        study_ctrl.allow_own_dialog(True)
        try:
            confirmed = confirm_exit_study_mode(
                study_bar,
                format_elapsed(study_ctrl.elapsed_seconds()),
                dark_mode=settings.dark_mode,
            )
        finally:
            study_ctrl.allow_own_dialog(False)

        if not confirmed:
            study_ctrl.refocus_now()
            return

        _complete_exit_study_mode()

    def _complete_exit_study_mode() -> None:
        study_timer.stop()
        study_elapsed_timer.stop()
        completed_mins = study_ctrl.stop()
        study_bar.set_locked(False)
        study_bar.hide()

        if completed_mins >= 1:
            storage.record_focus_session(completed_mins)
            stats_dlg = open_dialogs.get("stats")
            if isinstance(stats_dlg, StatsDialog) and stats_dlg.isVisible():
                stats_dlg.refresh()

        window.set_study_mode(False)
        tray.set_study_mode(False)
        if study_saved.get("was_upset"):
            mood_engine.trigger_upset()
            window.physics.mood = Mood.UPSET
            window.animator.mood = Mood.UPSET
        if study_saved.get("click_through"):
            window.set_click_through(True)
        if study_saved.get("second_pet"):
            friend.place_beside(window.physics.x, window.physics.y, float(window.width()), float(window.height()))
            friend.start()
        study_saved.clear()

        msg_en = (
            f"Study Mode finished — {completed_mins} min saved to Focus Statistics!"
            if completed_mins >= 1
            else "Study Mode exited. Welcome back!"
        )
        msg_bn = (
            f"স্টাডি মোড শেষ — {completed_mins} মিনিট পরিসংখ্যানে সেভ হয়েছে!"
            if completed_mins >= 1
            else "স্টাডি মোড বন্ধ করা হয়েছে।"
        )
        say(BilingualLine(msg_en, msg_bn), duration_ms=6000)
        QTimer.singleShot(300, flush_held_reminders)

    study_bar.refocus_requested.connect(refocus_study_pdf)
    study_bar.exit_requested.connect(request_exit_study_mode)

    monitor_timer = QTimer(app)
    monitor_timer.setInterval(5000)

    def poll_monitors() -> None:
        # Check DND transition (e.g. scheduled quiet hours ended) and flush held reminders.
        cur_dnd = dnd_now()
        if dnd_state["active"] and not cur_dnd:
            dnd_state["active"] = False
            flush_held_reminders()
        else:
            dnd_state["active"] = cur_dnd

        battery = read_battery_status()
        proc = read_active_process_name()
        reminders = storage.list_reminders(include_completed=False)
        open_todos = len(storage.list_todos(include_completed=False))
        events = scheduler.poll(
            battery=battery,
            active_process=proc,
            reminders=reminders,
            open_todo_count=open_todos,
        )
        if settings.eye_tracking_enabled and not eye_tracker.camera_active:
            idle_hit, idle_secs = idle_stare_monitor.poll()
            if idle_hit:
                on_stare_alert(idle_secs)
        if not cur_dnd and not study_ctrl.active:
            rc_total, rc_hit = check_existing_reels_limit(storage, settings)
            if rc_hit:
                say(build_reels_limit_line(rc_total, settings.reels_daily_limit), duration_ms=7000, rooster_sound="cluck")
            if is_summary_due(settings):
                from datetime import date as _date

                settings.last_summary_date = _date.today().isoformat()
                storage.save_settings(settings)
                show_daily_summary(manual=False)
            for dl, days_left in check_deadline_nudges(storage.list_deadlines(include_completed=False)):
                storage.mark_deadline_nudged(dl.id, days_left)
                if days_left == 0:
                    say(BilingualLine(f"Deadline TODAY: {dl.title}!", f"আজকে ডেডলাইন: {dl.title}!"), duration_ms=7500, rooster_sound="alarm")
                else:
                    say(
                        BilingualLine(
                            f"Countdown: {dl.title} is in {days_left} day(s).",
                            f"কাউন্টডাউন: {dl.title} আর {days_left} দিন বাকি!",
                        ),
                        duration_ms=7000,
                        rooster_sound="crow",
                    )
        for ev in events:
            if ev.kind == "wake":
                window.physics.set_screens(collect_screen_rects())
                window.move(int(round(window.physics.x)), int(round(window.physics.y)))
            elif ev.kind == "focus_done":
                if study_ctrl.active:
                    continue
                try:
                    mins = int(ev.detail)
                except ValueError:
                    mins = settings.focus_minutes
                storage.record_focus_session(mins)
                persist_focus_state()
                stats_dlg = open_dialogs.get("stats")
                if isinstance(stats_dlg, StatsDialog) and stats_dlg.isVisible():
                    stats_dlg.refresh()
                mood_engine.set_focus_active(False)
                mood_engine.trigger_happy()
                say(pick_line(FOCUS_BREAK_LINES, rng), rooster_sound="crow")
            elif ev.kind == "break_done":
                if study_ctrl.active:
                    continue
                persist_focus_state()
                window.set_focus_active(False)
                tray.set_focus_active(False)
                say(BilingualLine("Break is over! Ready for another round?", "বিরতি শেষ! আবার শুরু করবে নাকি?"))
            elif ev.kind == "water":
                if study_ctrl.active and settings.study_silence_health_breaks:
                    continue
                say(pick_line(WATER_LINES, rng))
            elif ev.kind == "eye_break":
                if study_ctrl.active and settings.study_silence_health_breaks:
                    continue
                say(pick_line(EYE_BREAK_LINES, rng))
            elif ev.kind == "posture_break":
                if study_ctrl.active and settings.study_silence_health_breaks:
                    continue
                say(pick_line(POSTURE_BREAK_LINES, rng))
            elif ev.kind == "todo_nudge":
                if study_ctrl.active:
                    continue
                say(
                    BilingualLine(
                        f"Gentle nudge: you have {ev.detail} open task(s).",
                        f"ছোট্ট মনে করিয়ে দেওয়া: তোমার {ev.detail}টি কাজ বাকি আছে।",
                    )
                )
            elif ev.kind == "battery_low":
                if study_ctrl.active:
                    if not dnd_now():
                        bubble.show_message(
                            select_display_text(pick_line(BATTERY_LOW_LINES, rng), settings.language),
                            window.frameGeometry(),
                            7000,
                        )
                else:
                    say(pick_line(BATTERY_LOW_LINES, rng), rooster_sound="alarm")
            elif ev.kind == "battery_full":
                if study_ctrl.active:
                    continue
                say(pick_line(BATTERY_FULL_LINES, rng), rooster_sound="crow")
            elif ev.kind == "app_comment":
                if study_ctrl.active:
                    continue
                blocked = (ev.detail, ev.detail.removesuffix(".exe")) if ev.detail else ()
                say(pick_app_comment(ev.detail, rng), blocked_terms=blocked)
            elif ev.kind == "reminder" and ev.reminder_id is not None:
                rem = next((r for r in reminders if r.id == ev.reminder_id), None)
                if rem is not None:
                    prompt_reminder(rem)

    monitor_timer.timeout.connect(poll_monitors)

    # Wire signals
    def on_update_result(info: object, err: str, manual: bool) -> None:
        if err:
            if manual:
                QMessageBox.information(window, "Tufan Updates", err)
            return
        if isinstance(info, UpdateInfo):
            msg = (
                f"Tufan v{info.latest_version} is available (you have v{info.current_version}).\n"
                "Updates are never installed automatically."
            )
            if manual:
                box = QMessageBox(window)
                box.setWindowTitle("Update Available")
                box.setText(msg)
                open_btn = box.addButton("Open Release Page", QMessageBox.ButtonRole.AcceptRole) if info.url else None
                box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if open_btn is not None and box.clickedButton() is open_btn and info.url:
                    QDesktopServices.openUrl(QUrl(info.url))
            elif not dnd_now() and not study_ctrl.active:
                bubble.show_message(
                    f"Update available: v{info.latest_version} (you have v{info.current_version}). Open Settings to view.",
                    window.frameGeometry(),
                    8500,
                )
        elif manual:
            QMessageBox.information(window, "Tufan Updates", f"You're up to date (v{__version__}).")

    notice_bridge.update_result.connect(on_update_result)
    notice_bridge.voice_notice.connect(
        lambda _code, msg: None if dnd_now() else bubble.show_message(msg, window.frameGeometry(), 7000)
    )
    guard.activation_requested.connect(window.bring_to_front)
    tray.show_requested.connect(window.bring_to_front)
    tray.reset_position_requested.connect(reset_pet_position)
    tray.click_through_toggled.connect(set_click_through)
    tray.dnd_toggled.connect(set_dnd)
    tray.todo_requested.connect(open_todo)
    tray.stats_requested.connect(open_stats)
    tray.settings_requested.connect(open_settings)
    tray.focus_toggle_requested.connect(toggle_focus)
    tray.game_requested.connect(open_game)
    tray.study_mode_requested.connect(start_study_mode)
    tray.study_exit_requested.connect(request_exit_study_mode)
    tray.study_refocus_requested.connect(refocus_study_pdf)

    window.study_mode_requested.connect(start_study_mode)
    window.study_exit_requested.connect(request_exit_study_mode)
    window.study_refocus_requested.connect(refocus_study_pdf)
    window.reminders_requested.connect(lambda: open_settings(reminders_tab=True))
    window.todo_requested.connect(open_todo)
    window.stats_requested.connect(open_stats)
    window.reels_requested.connect(open_reels)
    window.reels_increment_requested.connect(on_reels_increment)
    window.deadlines_requested.connect(open_deadlines)
    window.daily_summary_requested.connect(lambda: show_daily_summary(manual=True))
    window.settings_requested.connect(lambda: open_settings(reminders_tab=False))
    window.focus_toggle_requested.connect(toggle_focus)
    window.language_selected.connect(set_language)
    window.mute_toggled.connect(set_muted)
    window.dnd_toggled.connect(set_dnd)
    window.click_through_toggled.connect(set_click_through)
    window.window_walking_toggled.connect(set_window_walking)
    window.edge_climb_toggled.connect(set_edge_climb)
    window.second_pet_toggled.connect(set_second_pet)
    friend.hide_requested.connect(lambda: set_second_pet(False))
    window.skin_selected.connect(set_skin)
    window.feed_requested.connect(on_feed)
    window.pet_requested.connect(on_pet)
    window.ai_chat_requested.connect(open_ai_chat)
    window.hide_requested.connect(lambda: (stop_catch(), bubble.hide(), window.hide()))
    window.game_requested.connect(open_game)
    window.mood_selected.connect(on_mood_selected)
    window.pet_clicked.connect(on_pet_clicked)
    window.tumble_upset_triggered.connect(lambda: (stop_catch(), persist_upset(True), say(pick_line(UPSET_LINES, rng), rooster_sound="alarm")))
    window.apologized.connect(lambda: (persist_upset(False), say(pick_line(FORGIVEN_LINES, rng))))
    window.apology_dialog_requested.connect(open_apology_dialog)

    def quit_app() -> None:
        if study_ctrl.active:
            request_exit_study_mode()
            return
        study_timer.stop()
        study_elapsed_timer.stop()
        study_bar.set_locked(False)
        study_bar.close()
        monitor_timer.stop()
        catch_timer.stop()
        walk_timer.stop()
        eye_tracker.stop()
        cam_indicator.close()
        hotkey_mgr.unregister()
        app.removeNativeEventFilter(hotkey_mgr)
        settings.last_x = int(round(window.physics.x))
        settings.last_y = int(round(window.physics.y))
        persist_focus_state()
        window.stop_animation()
        friend.stop()
        bubble.hide()
        tray.hide()
        friend.close()
        window.close()
        voice.stop()
        storage.close()
        guard.release()
        app.quit()

    tray.quit_requested.connect(quit_app)
    window.quit_requested.connect(quit_app)
    app.aboutToQuit.connect(guard.release)

    tray.show()
    window.show()
    window.start_animation()
    if settings.second_pet_enabled:
        friend.place_beside(window.physics.x, window.physics.y, float(window.width()), float(window.height()))
        friend.start()
    monitor_timer.start()
    sync_walk_timer()
    if settings.update_check_enabled:
        QTimer.singleShot(2500, lambda: run_update_check(settings, manual=False))

    def announce_startup() -> None:
        if storage.recovered_from_corruption:
            say(
                BilingualLine(
                    "Your old settings database was damaged, so I backed it up and started fresh.",
                    "আগের সেটিংস ফাইল নষ্ট হয়েছিল, তাই ব্যাকআপ রেখে নতুন করে শুরু করেছি।",
                ),
                duration_ms=8000,
            )
            return
        missed = storage.list_missed_reminders()
        if missed:
            for r in missed:
                prompt_reminder(r)
        elif mood_engine.is_upset:
            say(pick_line(UPSET_LINES, rng))
        elif storage.repaired_settings:
            fixed = ", ".join(storage.repaired_settings[:4])
            say(
                BilingualLine(
                    f"A few damaged settings ({fixed}) were reset safely. Your reminders and tasks are intact!",
                    "কিছু নষ্ট সেটিংস নিরাপদে ঠিক করা হয়েছে — তোমার রিমাইন্ডার ও কাজ একদম ঠিক আছে!",
                ),
                duration_ms=8000,
            )
        elif storage.has_unprotected_secrets() and not dnd_now():
            bubble.show_message(
                "Warning: API keys are stored marked 'plain:' because DPAPI encryption was unavailable.",
                window.frameGeometry(),
                8500,
            )
        elif not settings.first_run_done:
            settings.first_run_done = True
            storage.save_settings(settings)
            show_first_run_guide()
        else:
            should_brief, reset_after = consume_startup_briefing_mode(settings)
            if should_brief and not dnd_now():
                bdata = build_startup_briefing(
                    storage, settings, rng=rng, one_time=reset_after
                )
                if reset_after:
                    settings.startup_briefing_mode = "off"
                    storage.save_settings(settings)
                if settings.startup_briefing_toast:
                    title, msg = format_briefing_toast(bdata)
                    threading.Thread(
                        target=send_windows_toast, args=(title, msg), daemon=True
                    ).start()
                bdlg = StartupBriefingDialog(
                    bdata, language=settings.language, dark_mode=settings.dark_mode, parent=window
                )
                bdlg.start_focus_requested.connect(toggle_focus)
                bdlg.open_todo_requested.connect(open_todo)
                open_dialogs["startup_briefing"] = bdlg
                bring_dialog_to_front(bdlg)
                return
            line, tag = pick_startup_greeting(
                festivals_enabled=settings.festivals_enabled,
                eid_date_iso=settings.eid_date,
                rng=rng,
            )
            cue = greeting_mood_hint(tag)
            if cue == "celebrate":
                window.animator.trigger_squash(0.5)
                mood_engine.trigger_excited()
            elif cue == "perk_up":
                window.animator.trigger_squash(0.32)
                mood_engine.trigger_happy()
            elif cue == "cozy":
                window.animator.trigger_pet(1.8)
            elif cue == "drowsy":
                mood_engine.force_mood(Mood.SLEEPY)
            say(line, rooster_sound="crow")

    QTimer.singleShot(600, announce_startup)

    return app.exec()
