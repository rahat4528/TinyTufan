"""Tests for Option A AI Chat & Push-to-Talk (Gemini Interactions API)."""

import io
import json
import urllib.error

import sys

import pytest

from tinytufan.app.logging_setup import redact_secrets
from tinytufan.features.ai_chat import (
    INTERACTIONS_URL,
    MAX_INLINE_AUDIO_BYTES,
    AiChatError,
    extract_interaction_text,
    parse_reply_text,
    send_audio_message,
    send_text_message,
)
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.ai_chat_dialog import AiChatDialog
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.settings_window import SettingsWindow


def test_parse_reply_and_extract_interactions_steps() -> None:
    payload = {
        "id": "int_abc",
        "steps": [
            {"type": "thought", "summary": "user wants food"},
            {
                "type": "model_output",
                "content": [{"type": "text", "text": "Yum, thanks! [ACTION: feed]"}],
            },
        ],
    }
    raw = extract_interaction_text(payload)
    reply = parse_reply_text(raw)
    assert reply.text == "Yum, thanks!"
    assert reply.action == "feed"

    # Disallowed action is safely downgraded to "none"
    unsafe = parse_reply_text("Sure! [ACTION: run_shell]")
    assert unsafe.text == "Sure!"
    assert unsafe.action == "none"


def test_send_text_uses_store_false_and_header_key() -> None:
    captured: dict = {}

    def fake_post(req, timeout):
        captured["url"] = req.full_url
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return json.dumps(
            {
                "steps": [
                    {"type": "model_output", "content": [{"type": "text", "text": "Meow! Ready to focus. [ACTION: start_focus]"}]}
                ]
            }
        ).encode("utf-8")

    reply = send_text_message(
        "Start a focus timer",
        api_key="AIzaFakeKey123456789012345678",
        model="gemini-helium",
        language="en",
        opener=fake_post,
    )
    assert captured["url"] == INTERACTIONS_URL
    assert captured["headers"]["x-goog-api-key"] == "AIzaFakeKey123456789012345678"
    assert captured["body"]["model"] == "gemini-helium"
    assert captured["body"]["store"] is False
    assert reply.text == "Meow! Ready to focus."
    assert reply.action == "start_focus"


def test_send_audio_and_errors() -> None:
    with pytest.raises(AiChatError, match="API key"):
        send_text_message("hi", api_key="")

    with pytest.raises(AiChatError, match="too long"):
        send_audio_message(b"0" * (MAX_INLINE_AUDIO_BYTES + 1), api_key="k")

    def fake_401(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b""))

    with pytest.raises(AiChatError, match="401"):
        send_text_message("hi", api_key="bad", opener=fake_401)

    seen_input: list = []

    def fake_audio_ok(req, timeout):
        body = json.loads(req.data.decode("utf-8"))
        seen_input.extend(body["input"])
        assert body["store"] is False
        return json.dumps(
            {"steps": [{"type": "model_output", "content": [{"type": "text", "text": "Heard you! [ACTION: pet]"}]}]}
        ).encode("utf-8")

    reply = send_audio_message(b"RIFFfakewav", api_key="valid", opener=fake_audio_ok)
    assert reply.text == "Heard you!"
    assert reply.action == "pet"
    assert any(part.get("type") == "audio" and part.get("mime_type") == "audio/wav" for part in seen_input)


def test_gemini_key_redacted_and_dpapi_persisted(tmp_path) -> None:
    leaked = "err AIzaSyD1234567890abcdefghijKLMN oops"
    assert "AIzaSyD1234567890abcdefghijKLMN" not in redact_secrets(leaked)

    storage = Storage(tmp_path / "tinytufan.db")
    try:
        s = AppSettings(
            ai_chat_enabled=True,
            gemini_api_key="AIzaSyTestStoredKey1234567890",
            gemini_model="gemini-3.5-flash-lite",
        )
        storage.save_settings(s)
        loaded = storage.load_settings()
        assert loaded.ai_chat_enabled is True
        assert loaded.gemini_api_key == "AIzaSyTestStoredKey1234567890"
        assert loaded.gemini_model == "gemini-3.5-flash-lite"

        dlg = SettingsWindow(storage, loaded)
        collected = dlg._collect_settings()
        assert collected.ai_chat_enabled is True
        assert collected.gemini_api_key == "AIzaSyTestStoredKey1234567890"
        assert collected.gemini_model == "gemini-3.5-flash-lite"
    finally:
        storage.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DPAPI encryption requires win32")
def test_dpapi_encrypts_api_keys_at_rest_on_windows(tmp_path) -> None:
    storage = Storage(tmp_path / "tinytufan_dpapi.db")
    try:
        storage.save_settings(AppSettings(gemini_api_key="AIzaSyDpapiCheck123456789"))
        raw_val = storage._conn.execute(
            "SELECT value FROM settings WHERE key='gemini_api_key'"
        ).fetchone()[0]
        assert raw_val.startswith("dpapi:")
    finally:
        storage.close()


def test_ai_chat_dialog_and_menu_entry(qtbot) -> None:
    win = PetWindow()
    qtbot.addWidget(win)
    menu = win.build_context_menu()
    play_menu = next(a.menu() for a in menu.actions() if a.text() == "Play")
    labels = [a.text() for a in play_menu.actions()]
    assert "Chat / Voice Command" in labels

    dlg = AiChatDialog(api_key="", model="gemini-helium", enabled=False)
    qtbot.addWidget(dlg)
    assert "off" in dlg._transcript.toPlainText().lower()
    dlg._input.setText("hello")
    dlg._on_send()
    # Disabled state safely blocks sending without error or crash
    assert dlg._busy is False
