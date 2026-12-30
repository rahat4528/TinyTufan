"""Privacy-first Gemini Interactions API client for AI chat & push-to-talk commands.

Uses only Python stdlib (urllib.request) so Tufan stays lightweight for PyInstaller.
Sends ``store: false`` so conversations are not retained on the server, and NEVER sends
screenshots, filenames, or active app process names.
"""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1/interactions"
DEFAULT_GEMINI_MODEL = "gemini-helium"
SUPPORTED_MODELS: tuple[tuple[str, str], ...] = (
    ("gemini-helium", "Gemini Helium (Fast default)"),
    ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite (Lowest cost)"),
    ("gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite (Lightweight)"),
)
MAX_INLINE_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MB cap for short push-to-talk clips

ALLOWED_ACTIONS: frozenset[str] = frozenset(
    {
        "none",
        "start_focus",
        "stop_focus",
        "dnd_on",
        "dnd_off",
        "tell_time_date",
        "read_tasks",
        "read_reels",
        "feed",
        "pet",
        "play_rps",
        "play_guess",
        "play_catch",
        "open_reminders",
        "open_todo",
        "open_stats",
        "say_sorry",
    }
)

_ACTION_TAG_RE = re.compile(r"\s*\[ACTION:\s*([a-z_]+)\s*\]\s*$", re.IGNORECASE)


class AiChatError(RuntimeError):
    """Raised when a Gemini chat or voice-command request fails cleanly."""


@dataclass(frozen=True)
class AiReply:
    """Parsed reply from Tufan's AI companion."""

    text: str
    action: str = "none"  # Guaranteed to be in ALLOWED_ACTIONS


def build_system_instruction(language: str = "both") -> str:
    """Create Tufan's concise, warm persona prompt with safe allow-listed actions."""
    if language == "bn":
        lang_rule = "Reply strictly in natural, friendly Bangla (বাংলা)."
    elif language == "en":
        lang_rule = "Reply strictly in warm, natural English."
    else:
        lang_rule = "Reply in the same language the user uses (English or Bangla)."
    actions = ", ".join(sorted(ALLOWED_ACTIONS))
    return (
        "You are a friendly Bangladeshi Deshi rooster (দেশি মোরগ) desktop companion. "
        "Keep every reply short (1 to 2 sentences, plain text, no markdown). "
        f"{lang_rule} "
        "If the user explicitly asks you to perform a pet command, append exactly one tag "
        f"at the very end like [ACTION: feed]. Allowed actions: {actions}. "
        "Otherwise omit the tag or use [ACTION: none]."
    )


def parse_reply_text(raw_text: str) -> AiReply:
    """Extract clean user-facing text and any safe allow-listed action tag."""
    text = raw_text.strip()
    action = "none"
    match = _ACTION_TAG_RE.search(text)
    if match:
        candidate = match.group(1).lower()
        if candidate in ALLOWED_ACTIONS:
            action = candidate
        text = text[: match.start()].strip()
    if not text and action != "none":
        text = "On it!"
    return AiReply(text=text, action=action)


def extract_interaction_text(payload: dict) -> str:
    """Extract trailing model_output text from an Interactions API response."""
    steps = payload.get("steps")
    if not isinstance(steps, list):
        return ""
    chunks: list[str] = []
    for step in reversed(steps):
        if not isinstance(step, dict) or step.get("type") != "model_output":
            if chunks:
                break
            continue
        content = step.get("content")
        if not isinstance(content, list):
            continue
        step_texts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                t = item.get("text")
                if isinstance(t, str) and t.strip():
                    step_texts.append(t)
        if step_texts:
            chunks.insert(0, "".join(step_texts))
    return "\n".join(chunks).strip()


def _default_post(req: urllib.request.Request, timeout: float) -> bytes:
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read(256 * 1024)


def _send_interaction(
    input_payload: str | list[dict],
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    language: str = "both",
    timeout: float = 25.0,
    opener: Callable[[urllib.request.Request, float], bytes] | None = None,
) -> AiReply:
    clean_key = api_key.strip()
    if not clean_key:
        raise AiChatError("Add your Gemini API key in Settings -> Extras & AI first.")

    chosen_model = model.strip() or DEFAULT_GEMINI_MODEL
    body = {
        "model": chosen_model,
        "input": input_payload,
        "system_instruction": build_system_instruction(language),
        "store": False,
    }
    raw_body = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        INTERACTIONS_URL,
        data=raw_body,
        headers={
            "x-goog-api-key": clean_key,
            "Content-Type": "application/json",
            "User-Agent": "Tufan-AI/1.0",
        },
        method="POST",
    )
    post = opener or _default_post
    try:
        resp_bytes = post(req, timeout)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise AiChatError("Gemini API key was rejected (401/403). Check your key in Settings.") from exc
        if exc.code == 429:
            raise AiChatError("Gemini rate limit reached (429). Please wait a moment and try again.") from exc
        raise AiChatError(f"Gemini API error (HTTP {exc.code}).") from exc
    except Exception as exc:
        raise AiChatError(f"Could not reach Gemini API: {exc}") from exc

    try:
        data = json.loads(resp_bytes.decode("utf-8"))
    except Exception as exc:
        raise AiChatError("Gemini returned an invalid JSON response.") from exc

    raw_text = extract_interaction_text(data)
    if not raw_text:
        raise AiChatError("Gemini returned an empty reply. Please try again.")
    return parse_reply_text(raw_text)


def send_text_message(
    user_text: str,
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    language: str = "both",
    opener: Callable[[urllib.request.Request, float], bytes] | None = None,
) -> AiReply:
    """Send a typed message to Gemini with store=false."""
    clean = user_text.strip()
    if not clean:
        raise AiChatError("Type a message first.")
    return _send_interaction(clean, api_key, model=model, language=language, opener=opener)


def send_audio_message(
    wav_bytes: bytes,
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    language: str = "both",
    opener: Callable[[urllib.request.Request, float], bytes] | None = None,
) -> AiReply:
    """Send a short push-to-talk WAV clip inline to Gemini with store=false."""
    if not wav_bytes:
        raise AiChatError("No audio was recorded. Hold the mic button and speak.")
    if len(wav_bytes) > MAX_INLINE_AUDIO_BYTES:
        raise AiChatError("Voice clip is too long. Please keep push-to-talk under 20 seconds.")
    b64 = base64.b64encode(wav_bytes).decode("ascii")
    inputs: list[dict] = [
        {
            "type": "text",
            "text": (
                "Listen to the user's short voice command or question and respond as Tufan. "
                "If they ask for a pet action, append the matching [ACTION: ...] tag."
            ),
        },
        {
            "type": "audio",
            "data": b64,
            "mime_type": "audio/wav",
        },
    ]
    return _send_interaction(inputs, api_key, model=model, language=language, opener=opener)
