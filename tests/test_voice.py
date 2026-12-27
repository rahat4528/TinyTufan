"""Unit tests for voice privacy sanitization, SSML, fake engine, and async queue."""

import io
import threading
import wave
from pathlib import Path

from tinytufan.voice.base import BANGLA_VOICE_NAME, VoiceSettings, sanitize_bangla_text
from tinytufan.voice.cache import AudioCache
from tinytufan.voice.engine import (
    VoiceEngine,
    build_bangla_ssml,
    scale_pcm_wav_volume,
    synthesize_azure_bangla,
)
from tinytufan.voice.fake import FakeVoiceEngine


def test_sanitize_bangla_text_removes_app_and_file_names() -> None:
    dirty = r"তুফান দেখছে secret.exe আর C:\Users\me\plan.txt ভালো!"
    cleaned = sanitize_bangla_text(dirty, blocked_terms=["secret.exe", "secret"])
    assert "secret" not in cleaned.lower()
    assert ".exe" not in cleaned.lower()
    assert "plan.txt" not in cleaned.lower()
    assert "তুফান" in cleaned


def test_build_bangla_ssml_escapes_xml() -> None:
    ssml = build_bangla_ssml("হ্যালো & <বন্ধু>").decode("utf-8")
    assert BANGLA_VOICE_NAME in ssml
    assert "&amp;" in ssml
    assert "&lt;বন্ধু&gt;" in ssml


def test_synthesize_azure_bangla_without_credentials_returns_none() -> None:
    assert synthesize_azure_bangla("হ্যালো", "", "southeastasia") is None
    assert synthesize_azure_bangla("হ্যালো", "key", "") is None
    assert synthesize_azure_bangla("   ", "key", "southeastasia") is None


def test_fake_voice_engine_respects_toggles_and_sanitization() -> None:
    fake = FakeVoiceEngine(VoiceSettings(voice_enabled=True, english_voice_enabled=True, bangla_voice_enabled=True))
    fake.speak("Hello friend", "en")
    fake.speak("হ্যালো code.exe", "bn", blocked_terms=["code.exe"])
    assert len(fake.history) == 2
    assert "code.exe" not in fake.history[1].text.lower()

    fake.update_settings(VoiceSettings(voice_enabled=False))
    fake.speak("Should not speak", "en")
    assert len(fake.history) == 2


def test_voice_engine_runs_off_main_thread_with_injected_backends() -> None:
    spoken_en: list[str] = []
    played_wav: list[bytes] = []
    done = threading.Event()

    def fake_en(text: str) -> None:
        spoken_en.append(text)

    def fake_bn(text: str, key: str, region: str) -> bytes:
        assert key == "dummy-key"
        assert region == "southeastasia"
        assert "secret.exe" not in text
        return b"RIFFfake"

    def fake_play(data: bytes) -> None:
        played_wav.append(data)
        done.set()

    engine = VoiceEngine(
        settings=VoiceSettings(
            azure_speech_key="dummy-key",
            azure_speech_region="southeastasia",
        ),
        english_speaker=fake_en,
        bangla_synthesizer=fake_bn,
        wav_player=fake_play,
    )
    try:
        engine.speak("Hi there!", "en")
        engine.speak("হ্যালো secret.exe", "bn", blocked_terms=["secret.exe"])
        assert done.wait(timeout=3.0)
        assert spoken_en == ["Hi there!"]
        assert played_wav == [b"RIFFfake"]
    finally:
        engine.stop()


def test_voice_engine_caches_repeated_bangla_and_notifies_once(tmp_path: Path) -> None:
    synth_calls = 0
    played = 0
    done = threading.Event()
    notices: list[str] = []

    def counting_synth(text: str, key: str, region: str) -> bytes:
        nonlocal synth_calls
        synth_calls += 1
        return b"RIFFcached"

    def counting_play(data: bytes, volume: int) -> None:
        nonlocal played
        played += 1
        if played == 2:
            done.set()

    engine = VoiceEngine(
        settings=VoiceSettings(azure_speech_key="k", azure_speech_region="r"),
        bangla_synthesizer=counting_synth,
        wav_player=counting_play,
        cache=AudioCache(tmp_path / "cache"),
        error_notifier=lambda code, _msg: notices.append(code),
    )
    try:
        engine.speak("হ্যালো বন্ধু", "bn")
        engine.speak("হ্যালো বন্ধু", "bn")
        assert done.wait(timeout=3.0)
        assert synth_calls == 1
        assert played == 2
        assert notices == []
    finally:
        engine.stop()


def test_missing_key_and_offline_notify_once_and_respect_mute(tmp_path: Path) -> None:
    notices: list[str] = []
    failed_done = threading.Event()

    def failing_synth(text: str, key: str, region: str) -> None:
        failed_done.set()
        return None

    engine = VoiceEngine(
        settings=VoiceSettings(azure_speech_key="", azure_speech_region=""),
        bangla_synthesizer=failing_synth,
        cache=AudioCache(tmp_path / "cache"),
        error_notifier=lambda code, _msg: notices.append(code),
    )
    try:
        # Missing key notifies only once
        engine.speak("হ্যালো", "bn")
        engine.speak("আবার হ্যালো", "bn")
        assert notices == ["missing_key"]

        # Network failure notifies only once and never crashes
        engine.update_settings(VoiceSettings(azure_speech_key="k", azure_speech_region="r"))
        engine.speak("হ্যালো", "bn")
        engine.speak("আবার হ্যালো", "bn")
        assert failed_done.wait(timeout=3.0)
        assert notices.count("network_error") <= 1

        # Muted suppresses further calls
        notices.clear()
        engine.update_settings(VoiceSettings(muted=True, azure_speech_key="", azure_speech_region=""))
        engine.speak("হ্যালো", "bn")
        assert notices == []
    finally:
        engine.stop()


def test_scale_pcm_wav_volume_attenuates_samples() -> None:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((10000).to_bytes(2, "little", signed=True) * 10)
    raw = buf.getvalue()
    scaled = scale_pcm_wav_volume(raw, 50)
    with wave.open(io.BytesIO(scaled), "rb") as w:
        sample = int.from_bytes(w.readframes(1), "little", signed=True)
    assert 4900 <= sample <= 5100
