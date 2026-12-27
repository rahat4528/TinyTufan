"""Application bootstrap tying together state, moods, voice, monitors, games, UI, and storage."""

from __future__ import annotations

import random
import sys
import time

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QDialog

from tinytufan import __app_name__
from tinytufan.app.autostart import set_start_with_windows
from tinytufan.app.logging_setup import configure_logging
from tinytufan.app.single_instance import SingleInstanceGuard
from tinytufan.features.scheduler import FeatureScheduler
from tinytufan.games.logic import CatchMeGame, dodge_position
from tinytufan.monitors.system import read_active_process_name, read_battery_status
from tinytufan.pet.dialogue import (
    BATTERY_FULL_LINES,
    BATTERY_LOW_LINES,
    FOCUS_BREAK_LINES,
    FOCUS_START_LINES,
    FORGIVEN_LINES,
    GREETING_LINES,
    UPSET_GAME_REFUSAL_LINES,
    UPSET_LINES,
    WATER_LINES,
    BilingualLine,
    pick_app_comment,
    pick_line,
    pick_mood_line,
    select_display_text,
)
from tinytufan.pet.moods import Mood, MoodEngine
from tinytufan.pet.physics import pick_screen_for_point
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.apology_dialog import ApologyDialog
from tinytufan.ui.game_panels import CatchMeDialog, GuessNumberDialog, RpsDialog
from tinytufan.ui.pet_window import PetWindow, collect_screen_rects
from tinytufan.ui.settings_window import SettingsWindow
from tinytufan.ui.speech_bubble import SpeechBubble
from tinytufan.ui.tray import TrayController
from tinytufan.voice.base import VoiceSettings
from tinytufan.voice.engine import VoiceEngine


def _to_voice_settings(s: AppSettings) -> VoiceSettings:
    return VoiceSettings(
        voice_enabled=s.voice_enabled,
        volume=s.voice_volume,
        muted=s.voice_muted,
        english_voice_enabled=s.english_voice_enabled,
        bangla_voice_enabled=s.bangla_voice_enabled,
        azure_speech_key=s.azure_speech_key,
        azure_speech_region=s.azure_speech_region,
    )


class _NoticeBridge(QObject):
    """Safely marshals background voice error notices onto the Qt UI thread."""

    voice_notice = Signal(str, str)


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(__app_name__)
    app.setQuitOnLastWindowClosed(False)

    guard = SingleInstanceGuard(parent=app)
    if not guard.acquire():
        return 0

    notice_bridge = _NoticeBridge(app)
    storage = Storage()
    settings = storage.load_settings()
    voice = VoiceEngine(
        settings=_to_voice_settings(settings),
        error_notifier=lambda code, msg: notice_bridge.voice_notice.emit(code, msg),
    )
    scheduler = FeatureScheduler(settings=settings, clock=time.monotonic)
    mood_engine = MoodEngine(clock=time.monotonic, is_upset=settings.is_upset)
    catch_game = CatchMeGame(target_catches=5)
    rng = random.Random()

    window = PetWindow(mood_engine=mood_engine)
    window.set_language(settings.language)
    window.set_muted(settings.voice_muted)
    bubble = SpeechBubble()
    tray = TrayController(parent=app)

    open_dialogs: dict[str, QDialog] = {}

    def persist_upset(is_upset: bool) -> None:
        settings.is_upset = is_upset
        storage.save_settings(settings)

    def say(line: BilingualLine, blocked_terms: tuple[str, ...] = (), duration_ms: int = 5500) -> None:
        bubble.show_message(select_display_text(line, settings.language), window.frameGeometry(), duration_ms)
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
        window.hop_to(x, y)

    def stop_catch() -> None:
        catch_game.stop()
        catch_timer.stop()

    def catch_tick() -> None:
        if not catch_game.active:
            catch_timer.stop()
            return
        result = catch_game.tick(0.1)
        dlg = open_dialogs.get("catch")
        if result == "lost":
            catch_timer.stop()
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
                window.hop_to(new_pos[0], new_pos[1])
        if isinstance(dlg, CatchMeDialog):
            dlg.refresh_status()

    catch_timer = QTimer(app)
    catch_timer.setInterval(100)
    catch_timer.timeout.connect(catch_tick)

    def open_game(kind: str) -> None:
        # While upset, Tufan refuses games (but still delivers alerts).
        if not mood_engine.can_play_games:
            say(pick_line(UPSET_GAME_REFUSAL_LINES, rng))
            return

        mood_engine.record_interaction()
        existing = open_dialogs.get(kind)
        if existing is not None and existing.isVisible():
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return

        if kind == "rps":
            dlg = RpsDialog(window)
            dlg.message_emitted.connect(lambda en, bn: say(BilingualLine(en, bn)))
            open_dialogs["rps"] = dlg
            dlg.show()
        elif kind == "guess":
            dlg = GuessNumberDialog(window)
            dlg.message_emitted.connect(lambda en, bn: say(BilingualLine(en, bn)))
            open_dialogs["guess"] = dlg
            dlg.show()
        elif kind == "catch":
            dlg = CatchMeDialog(catch_game, window)

            def start_catch() -> None:
                if not mood_engine.can_play_games:
                    say(pick_line(UPSET_GAME_REFUSAL_LINES, rng))
                    return
                catch_game.start()
                catch_timer.start()
                mood_engine.trigger_excited()
                hop_random()
                say(BilingualLine("Try to catch me!", "আমাকে ধরার চেষ্টা করো!"))

            dlg.start_requested.connect(start_catch)
            dlg.stop_requested.connect(stop_catch)
            dlg.finished.connect(stop_catch)
            open_dialogs["catch"] = dlg
            dlg.show()

    def on_pet_clicked() -> None:
        mood_engine.record_interaction()
        if not catch_game.active:
            return
        won = catch_game.record_catch()
        dlg = open_dialogs.get("catch")
        if won:
            catch_timer.stop()
            mood_engine.trigger_happy()
            if isinstance(dlg, CatchMeDialog):
                dlg.refresh_status("You caught me! Great reflexes!")
            say(BilingualLine("You caught me! Great reflexes!", "ধরে ফেলেছো! দারুণ রিফ্লেক্স!"))
        else:
            if isinstance(dlg, CatchMeDialog):
                dlg.refresh_status()
            hop_random()

    def on_mood_selected(mood: Mood) -> None:
        mood_engine.force_mood(mood)
        if mood == Mood.UPSET:
            persist_upset(True)
        else:
            persist_upset(False)
        window.physics.mood = mood
        window.animator.mood = mood
        window.update()
        say(pick_mood_line(mood, rng))

    def toggle_focus() -> None:
        if scheduler.focus_phase is None:
            scheduler.start_focus()
            window.set_focus_active(True)
            tray.set_focus_active(True)
            say(pick_line(FOCUS_START_LINES, rng))
        else:
            scheduler.stop_focus()
            window.set_focus_active(False)
            tray.set_focus_active(False)
            say(BilingualLine("Focus timer stopped.", "ফোকাস টাইমার বন্ধ করা হলো।"))

    def open_settings(reminders_tab: bool = False) -> None:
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
            scheduler.update_settings(updated)
            voice.update_settings(_to_voice_settings(updated))
            if updated.start_with_windows != old_autostart:
                set_start_with_windows(updated.start_with_windows)

        dlg.settings_saved.connect(on_saved)
        open_dialogs["settings"] = dlg
        dlg.show()

    def set_language(lang: str) -> None:
        settings.language = lang
        storage.save_settings(settings)
        window.set_language(lang)

    def set_muted(muted: bool) -> None:
        settings.voice_muted = bool(muted)
        storage.save_settings(settings)
        window.set_muted(settings.voice_muted)
        voice.update_settings(_to_voice_settings(settings))

    def open_apology_dialog() -> None:
        dlg = ApologyDialog(window)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            window.accept_apology()

    monitor_timer = QTimer(app)
    monitor_timer.setInterval(5000)

    def poll_monitors() -> None:
        battery = read_battery_status()
        proc = read_active_process_name()
        reminders = storage.list_reminders(include_completed=False)
        events = scheduler.poll(battery=battery, active_process=proc, reminders=reminders)
        for ev in events:
            if ev.kind == "wake":
                window.physics.set_screens(collect_screen_rects())
                window.move(int(round(window.physics.x)), int(round(window.physics.y)))
            elif ev.kind == "focus_done":
                mood_engine.set_focus_active(False)
                mood_engine.trigger_happy()
                say(pick_line(FOCUS_BREAK_LINES, rng))
            elif ev.kind == "break_done":
                window.set_focus_active(False)
                tray.set_focus_active(False)
                say(BilingualLine("Break is over! Ready for another round?", "বিরতি শেষ! আবার শুরু করবে নাকি?"))
            elif ev.kind == "water":
                say(pick_line(WATER_LINES, rng))
            elif ev.kind == "battery_low":
                say(pick_line(BATTERY_LOW_LINES, rng))
            elif ev.kind == "battery_full":
                say(pick_line(BATTERY_FULL_LINES, rng))
            elif ev.kind == "app_comment":
                blocked = (ev.detail, ev.detail.removesuffix(".exe")) if ev.detail else ()
                say(pick_app_comment(ev.detail, rng), blocked_terms=blocked)
            elif ev.kind == "reminder":
                say(BilingualLine(f"Reminder: {ev.detail}", f"মনে করিয়ে দিচ্ছি: {ev.detail}"))
                if ev.reminder_id is not None:
                    if ev.recurrence == "daily":
                        storage.advance_daily_reminder(ev.reminder_id)
                    else:
                        storage.mark_reminder_completed(ev.reminder_id)

    monitor_timer.timeout.connect(poll_monitors)

    # Wire signals
    notice_bridge.voice_notice.connect(
        lambda _code, msg: bubble.show_message(msg, window.frameGeometry(), 7000)
    )
    guard.activation_requested.connect(window.bring_to_front)
    tray.show_requested.connect(window.bring_to_front)
    tray.settings_requested.connect(open_settings)
    tray.focus_toggle_requested.connect(toggle_focus)
    tray.game_requested.connect(open_game)

    window.reminders_requested.connect(lambda: open_settings(reminders_tab=True))
    window.settings_requested.connect(lambda: open_settings(reminders_tab=False))
    window.focus_toggle_requested.connect(toggle_focus)
    window.language_selected.connect(set_language)
    window.mute_toggled.connect(set_muted)
    window.hide_requested.connect(lambda: (stop_catch(), bubble.hide(), window.hide()))
    window.game_requested.connect(open_game)
    window.mood_selected.connect(on_mood_selected)
    window.pet_clicked.connect(on_pet_clicked)
    window.tumble_upset_triggered.connect(lambda: (stop_catch(), persist_upset(True), say(pick_line(UPSET_LINES, rng))))
    window.apologized.connect(lambda: (persist_upset(False), say(pick_line(FORGIVEN_LINES, rng))))
    window.apology_dialog_requested.connect(open_apology_dialog)

    def quit_app() -> None:
        monitor_timer.stop()
        catch_timer.stop()
        window.stop_animation()
        bubble.hide()
        tray.hide()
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
    monitor_timer.start()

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
            titles = ", ".join(r.text for r in missed[:3])
            extra = f" (+{len(missed) - 3} more)" if len(missed) > 3 else ""
            say(
                BilingualLine(
                    f"Welcome back! Missed reminders: {titles}{extra}",
                    f"ফিরে এসেছো! মিস হওয়া রিমাইন্ডার আছে: {len(missed)}টি।",
                ),
                duration_ms=8000,
            )
            for r in missed:
                if r.recurrence == "daily":
                    storage.advance_daily_reminder(r.id)
                else:
                    storage.mark_reminder_completed(r.id)
        elif mood_engine.is_upset:
            say(pick_line(UPSET_LINES, rng))
        else:
            say(pick_line(GREETING_LINES, rng))

    QTimer.singleShot(600, announce_startup)

    return app.exec()
