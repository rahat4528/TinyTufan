"""Tests for Chrome MV3 Instagram Reels extension, native messaging host, and PC/Phone breakdown."""

from __future__ import annotations

import io
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tufan.features.reels import build_reels_status_line, check_existing_reels_limit
from tufan.features.reels_native_host import (
    HOST_NAME,
    handle_native_message,
    read_native_message,
    run_native_host,
    write_native_host_manifest,
    write_native_message,
)
from tufan.storage.database import AppSettings, Storage
from tufan.ui.reels_dialog import ReelsDialog


def test_reels_pc_phone_breakdown_dedup_and_legacy_migration(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "CREATE TABLE reels_daily (day TEXT PRIMARY KEY, count INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO reels_daily (day, count, updated_at) VALUES ('2026-12-29', 5, '2026-12-29T10:00:00')"
    )
    conn.commit()
    conn.close()

    store = Storage(db_path)
    try:
        t1 = datetime(2026, 12, 29, 12, 0)
        # Legacy total-only row migrates cleanly to phone_count
        assert store.get_reels_breakdown(t1) == (5, 0, 5)

        # Unique PC Reel increments pc_count once; duplicate same day ignored
        assert store.record_pc_reel("ABC123xyz", now=t1) == (True, 6)
        assert store.record_pc_reel("ABC123xyz", now=t1) == (False, 6)
        assert store.get_reels_breakdown(t1) == (6, 1, 5)

        # Next day accepts same Reel ID again cleanly
        t2 = t1 + timedelta(days=1)
        assert store.record_pc_reel("ABC123xyz", now=t2) == (True, 1)
        assert store.get_reels_breakdown(t2) == (1, 1, 0)

        # Heartbeat connection state
        assert store.is_reels_extension_connected(now=t1) is False
        store.record_reels_heartbeat(now=t1)
        assert store.is_reels_extension_connected(now=t1 + timedelta(seconds=30)) is True
        assert store.is_reels_extension_connected(now=t1 + timedelta(seconds=120)) is False

        # Limit check detects PC increments once per day
        s = AppSettings(reels_counter_enabled=True, reels_daily_limit=6)
        assert check_existing_reels_limit(store, s, now=t1) == (6, True)
        assert check_existing_reels_limit(store, s, now=t1) == (6, False)

        # Status line shows "not connected" when disconnected & 0 PC
        line = build_reels_status_line(2, 10, pc_count=0, phone_count=2, connected=False)
        assert "not connected" in line.en.lower()
    finally:
        store.close()


def test_native_messaging_stdio_protocol_pause_and_manifest(tmp_path: Path) -> None:
    db_path = tmp_path / "native.db"
    in_buf = io.BytesIO()
    out_buf = io.BytesIO()
    write_native_message(in_buf, {"type": "ping"})
    write_native_message(in_buf, {"type": "reel_view", "reel_id": "Reel_01"})
    write_native_message(in_buf, {"type": "reel_view", "reel_id": "Reel_01"})
    write_native_message(in_buf, {"type": "reel_view", "reel_id": "bad/id;rm"})
    write_native_message(in_buf, {"type": "exec"})
    in_buf.seek(0)

    assert run_native_host(stdin=in_buf, stdout=out_buf, db_path=db_path) == 0
    out_buf.seek(0)
    r1 = read_native_message(out_buf)
    r2 = read_native_message(out_buf)
    r3 = read_native_message(out_buf)
    r4 = read_native_message(out_buf)
    r5 = read_native_message(out_buf)
    assert r1 and r1["ok"] is True and r1["connected"] is True
    assert r2 and r2["counted"] is True and r2["pc"] == 1
    assert r3 and r3["counted"] is False and r3["pc"] == 1
    assert r4 and r4["ok"] is False and r4["error"] == "invalid_reel_id"
    assert r5 and r5["ok"] is False and r5["error"] == "unsupported_type"

    # Paused mode ignores new Reel IDs
    store = Storage(db_path)
    try:
        store.save_settings(AppSettings(reels_paused=True))
        paused_resp = handle_native_message({"type": "reel_view", "reel_id": "Reel_02"}, store)
        assert paused_resp["counted"] is False and paused_resp["reason"] == "paused"
    finally:
        store.close()

    # Manifest enforces valid 32-char Chrome Extension ID and zero open port
    with pytest.raises(ValueError, match="32 lowercase"):
        write_native_host_manifest("short-id", output_dir=tmp_path / "nh")
    valid_id = "a" * 32
    mpath = write_native_host_manifest(valid_id, target_exe=tmp_path / "Tufan.exe", output_dir=tmp_path / "nh")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    assert manifest["name"] == HOST_NAME
    assert manifest["type"] == "stdio"
    assert manifest["allowed_origins"] == [f"chrome-extension://{valid_id}/"]

    # Extension manifest stays scoped to instagram.com with nativeMessaging only and fixed key/ID
    ext_manifest = json.loads(
        (Path(__file__).resolve().parent.parent / "extensions" / "tufan_reels_chrome" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    from tufan.features.reels_native_host import (
        FIXED_CHROME_EXTENSION_ID,
        derive_extension_id_from_key,
        unregister_chrome_native_host,
    )

    assert ext_manifest["permissions"] == ["nativeMessaging"]
    assert ext_manifest["host_permissions"] == ["*://*.instagram.com/*"]
    assert derive_extension_id_from_key(ext_manifest["key"]) == FIXED_CHROME_EXTENSION_ID
    assert unregister_chrome_native_host(output_dir=tmp_path / "nh") in (True, False)


def test_reels_dialog_shows_not_connected_connected_and_pause(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "dlg.db")
    try:
        dlg = ReelsDialog(store, daily_limit=10)
        qtbot.addWidget(dlg)
        assert "Not connected" in dlg._conn_label.text()
        assert "PC (Chrome): Not connected" in dlg._breakdown_label.text()

        store.record_reels_heartbeat()
        store.record_pc_reel("XYZ987")
        dlg.refresh()
        assert "Connected" in dlg._conn_label.text()
        assert "PC (Chrome): 1" in dlg._breakdown_label.text()

        dlg._pause_btn.setChecked(True)
        assert "Paused" in dlg._conn_label.text()
    finally:
        store.close()
