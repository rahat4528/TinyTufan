"""Unit tests for voice privacy sanitization, SSML, fake engine, and async queue."""

import threading

from tinytufan.voice.base import BANGLA_VOICE_NAME, VoiceSettings, sanitize_bangla_text
from tinytufan.voice.engine import VoiceEngine, build_bangla_ssml, synthesize_azure_bangla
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
