"""Warm-styled AI Chat & Push-to-Talk dialog for Tufan (Option A: Gemini API)."""

from __future__ import annotations

import threading

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from tufan.features.ai_chat import (
    AiChatError,
    AiReply,
    send_audio_message,
    send_text_message,
)
from tufan.features.assistant_commands import AssistantCommand, parse_local_command
from tufan.ui.speech_bubble import choose_bilingual_font
from tufan.ui.theme import danger_button_style, dialog_stylesheet, secondary_button_style
from tufan.voice.recorder import PushToTalkRecorder, RecorderError


class AiChatDialog(QDialog):
    """Compact chat window with explicit Push-to-Talk microphone button (never always-on)."""

    reply_received = Signal(str, str)       # (reply_text, action)
    local_command_requested = Signal(object)  # AssistantCommand (offline-first, allowlisted)
    error_received = Signal(str)
    _bg_done = Signal(object, str)          # (AiReply | None, error_msg)

    MAX_PTT_MS = 20_000

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-helium",
        language: str = "both",
        enabled: bool = False,
        dark_mode: bool = False,
        recorder: PushToTalkRecorder | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._api_key = api_key
        self._model = model
        self._language = language
        self._enabled = enabled
        self._dark_mode = dark_mode
        self._recorder = recorder or PushToTalkRecorder()
        self._busy = False

        self.setWindowTitle("Chat with Tufan (AI & Voice)")
        self.setMinimumSize(400, 380)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        self.setFont(choose_bilingual_font(9))

        self._privacy = QLabel(
            "Privacy & Speech: Off by default. Local commands (time, tasks, Reels, timer, reminder, "
            "focus, DND, web search, allowlisted apps) run offline with zero API calls. "
            "Push-to-Talk records locally via Windows MCI and sends ONLY that clip to Gemini (store=false) "
            "for English or Bangla understanding; temp WAV is deleted immediately. "
            "Tufan replies with text bubbles + real rooster sounds only (never arbitrary shell commands).",
            self,
        )
        self._privacy.setWordWrap(True)
        bg = "#382F29" if dark_mode else "#FDF0DF"
        fg = "#FFE6C4" if dark_mode else "#6B442A"
        self._privacy.setStyleSheet(
            f"color: {fg}; background: {bg}; border-radius: 6px; padding: 6px; font-size: 11px;"
        )

        self._transcript = QTextBrowser(self)
        self._transcript.setOpenExternalLinks(False)
        if not self._enabled:
            self._append_system(
                "AI Chat is currently off. Enable it and add your Gemini API key in Settings → Extras & AI."
            )
        elif not self._api_key.strip():
            self._append_system(
                "Add your Gemini API key in Settings → Extras & AI to start chatting."
            )
        else:
            self._append_system(
                "Say hi or use Push-to-Talk! Try: \"start a focus timer\", \"give me a treat\", or \"play rock paper scissors\"."
            )

        self._input = QLineEdit(self)
        self._input.setPlaceholderText("Type a message for Tufan (English or বাংলা)...")
        self._input.returnPressed.connect(self._on_send)

        self._send_btn = QPushButton("Send", self)
        self._send_btn.clicked.connect(self._on_send)

        self._ptt_btn = QPushButton("🎤 Hold to Talk", self)
        self._ptt_btn.setStyleSheet(secondary_button_style(dark_mode))
        self._ptt_btn.pressed.connect(self._on_ptt_press)
        self._ptt_btn.released.connect(self._on_ptt_release)

        self._mic_indicator = QLabel("Mic: Off (Push-to-Talk only)", self)
        self._status = QLabel("", self)

        input_row = QHBoxLayout()
        input_row.addWidget(self._input, 1)
        input_row.addWidget(self._send_btn)

        ptt_row = QHBoxLayout()
        ptt_row.addWidget(self._ptt_btn)
        ptt_row.addWidget(self._mic_indicator)
        ptt_row.addWidget(self._status, 1)

        from PySide6.QtWidgets import QCheckBox

        self._wake_cb = QCheckBox(
            'Optional "Hey Tufan" wake word (off by default — requires local wake-word engine, not bundled)',
            self,
        )
        self._wake_cb.setEnabled(False)
        self._wake_cb.setChecked(False)

        root = QVBoxLayout(self)
        root.addWidget(self._privacy)
        root.addWidget(self._transcript, 1)
        root.addLayout(input_row)
        root.addLayout(ptt_row)
        root.addWidget(self._wake_cb)

        self._ptt_cap = QTimer(self)
        self._ptt_cap.setSingleShot(True)
        self._ptt_cap.setInterval(self.MAX_PTT_MS)
        self._ptt_cap.timeout.connect(self._on_ptt_release)

        self._bg_done.connect(self._on_bg_done)

    def update_config(self, api_key: str, model: str, language: str, enabled: bool) -> None:
        self._api_key = api_key
        self._model = model
        self._language = language
        self._enabled = enabled

    def _append_line(self, speaker: str, text: str) -> None:
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self._transcript.append(f"<b>{speaker}:</b> {safe}")

    def _append_system(self, text: str) -> None:
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self._transcript.append(f"<i>{safe}</i>")

    def _set_busy(self, busy: bool, status: str = "") -> None:
        self._busy = busy
        self._send_btn.setEnabled(not busy)
        self._ptt_btn.setEnabled(not busy)
        self._input.setEnabled(not busy)
        self._status.setText(status)

    def _guard_ready(self) -> bool:
        if not self._enabled:
            self._append_system("Enable AI Chat in Settings → Extras & AI first.")
            return False
        if not self._api_key.strip():
            self._append_system("Add your Gemini API key in Settings → Extras & AI first.")
            return False
        return True

    def append_assistant_reply(self, text: str) -> None:
        self._append_line("Tufan", text)

    def _on_send(self) -> None:
        if self._busy:
            return
        text = self._input.text().strip()
        if not text:
            return
        local_cmd = parse_local_command(text)
        if local_cmd is not None:
            self._input.clear()
            self._append_line("You", text)
            self.local_command_requested.emit(local_cmd)
            return
        if not self._guard_ready():
            return
        self._input.clear()
        self._append_line("You", text)
        self._set_busy(True, "Thinking...")
        api_key, model, lang = self._api_key, self._model, self._language

        def _worker() -> None:
            try:
                reply = send_text_message(text, api_key=api_key, model=model, language=lang)
                self._bg_done.emit(reply, "")
            except AiChatError as exc:
                self._bg_done.emit(None, str(exc))

        threading.Thread(target=_worker, name="tufan-ai-text", daemon=True).start()

    def _on_ptt_press(self) -> None:
        if self._busy or not self._guard_ready():
            return
        try:
            self._recorder.start()
        except RecorderError as exc:
            self._append_system(str(exc))
            self.error_received.emit(str(exc))
            return
        self._ptt_btn.setText("⏹ Release to Send")
        self._ptt_btn.setStyleSheet(danger_button_style())
        self._mic_indicator.setText("● MIC ON")
        self._status.setText("Recording (max 20s)...")
        self._ptt_cap.start()

    def _on_ptt_release(self) -> None:
        self._ptt_cap.stop()
        if not self._recorder.is_recording:
            return
        self._ptt_btn.setText("🎤 Hold to Talk")
        self._ptt_btn.setStyleSheet(secondary_button_style(self._dark_mode))
        self._mic_indicator.setText("Mic: Off (Push-to-Talk only)")
        try:
            wav_bytes = self._recorder.stop()
        except RecorderError as exc:
            self._append_system(str(exc))
            self._status.setText("")
            return
        if not wav_bytes:
            self._status.setText("Clip was empty.")
            return
        self._append_line("You", "[voice clip]")
        self._set_busy(True, "Sending voice clip...")
        api_key, model, lang = self._api_key, self._model, self._language

        def _worker() -> None:
            try:
                reply = send_audio_message(wav_bytes, api_key=api_key, model=model, language=lang)
                self._bg_done.emit(reply, "")
            except AiChatError as exc:
                self._bg_done.emit(None, str(exc))

        threading.Thread(target=_worker, name="tufan-ai-voice", daemon=True).start()

    def _on_bg_done(self, reply_obj: object, err: str) -> None:
        self._set_busy(False, "")
        if err:
            self._append_system(err)
            self.error_received.emit(err)
            return
        if isinstance(reply_obj, AiReply):
            self._append_line("Tufan", reply_obj.text)
            self.reply_received.emit(reply_obj.text, reply_obj.action)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self._ptt_cap.stop()
        self._recorder.cancel()
        super().closeEvent(event)
