"""Tests for Step 5C: safe allowlisted Cortana-style assistant commands (offline-first, EN/BN)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tufan.features.ai_chat import ALLOWED_ACTIONS, parse_reply_text
from tufan.features.assistant_commands import (
    SAFE_APP_ALLOWLIST,
    build_safe_search_url,
    parse_local_command,
    reminder_due_iso,
)
from tufan.ui.ai_chat_dialog import AiChatDialog


def test_parse_local_commands_allowlist_and_confirmation() -> None:
    assert parse_local_command("what time is it?").kind == "tell_time_date"
    assert parse_local_command("কয়টা বাজে?").kind == "tell_time_date"
    assert parse_local_command("my tasks").kind == "read_tasks"
    assert parse_local_command("how many reels").kind == "read_reels"
    assert parse_local_command("start focus").kind == "start_focus"
    assert parse_local_command("turn on dnd").kind == "dnd_on"
    assert parse_local_command("dnd off").kind == "dnd_off"

    t = parse_local_command("set timer for 5 min")
    assert t and t.kind == "set_timer" and t.seconds == 300
    r = parse_local_command("remind me in 15 min to drink water")
    assert r and r.kind == "set_reminder" and r.seconds == 900 and r.arg == "drink water"
    assert reminder_due_iso(60, now=datetime(2026, 12, 30, 10, 0, 0)) == "2026-12-30T10:01:00"

    s = parse_local_command("search python tutorials")
    assert s and s.kind == "search_web" and s.arg == "python tutorials"
    assert build_safe_search_url("a & b") == "https://www.google.com/search?q=a+%26+b"

    # Allowlisted apps allowed; arbitrary commands strictly blocked!
    ok_app = parse_local_command("open calculator")
    assert ok_app and ok_app.kind == "open_app" and ok_app.arg in SAFE_APP_ALLOWLIST
    blocked = parse_local_command("open powershell -c rm -rf /")
    assert blocked and blocked.kind == "open_blocked"

    # Destructive commands always require confirmation
    clr = parse_local_command("clear completed tasks")
    assert clr and clr.kind == "clear_done_todos" and clr.needs_confirm is True
    qt = parse_local_command("quit tufan")
    assert qt and qt.kind == "quit_app" and qt.needs_confirm is True

    # AI tag parser rejects unallowlisted shell tags
    assert parse_reply_text("Sure [ACTION: run_shell]").action == "none"
    assert "read_reels" in ALLOWED_ACTIONS and "dnd_on" in ALLOWED_ACTIONS


def test_ai_chat_dialog_routes_offline_command_without_api_key(qtbot) -> None:
    dlg = AiChatDialog(api_key="", enabled=False)
    qtbot.addWidget(dlg)
    assert dlg._wake_cb.isChecked() is False
    assert dlg._wake_cb.isEnabled() is False
    assert "Not available yet" in dlg._wake_cb.text()
    assert "Mic: Off" in dlg._mic_indicator.text()
    assert "store=false" in dlg._privacy.text()

    with qtbot.waitSignal(dlg.local_command_requested, timeout=1000) as sig:
        dlg._input.setText("what time is it?")
        dlg._on_send()
    assert sig.args[0].kind == "tell_time_date"
