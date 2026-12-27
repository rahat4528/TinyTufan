"""Unit tests for all moods, clear triggers, upset persistence, and varied dialogue."""

from datetime import datetime
from pathlib import Path

from tinytufan.pet.dialogue import MOOD_LINES, UPSET_GAME_REFUSAL_LINES
from tinytufan.pet.moods import ALL_MOODS, Mood, MoodEngine
from tinytufan.pet.states import PetState
from tinytufan.storage.database import AppSettings, Storage


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def test_every_mood_trigger_and_priority() -> None:
    clk = FakeClock()
    now_holder = [datetime(2026, 12, 28, 14, 0, 0)]
    eng = MoodEngine(clk, now_fn=lambda: now_holder[0])

    # Baseline content
    assert eng.current_mood() == Mood.CONTENT

    # Happy reaction
    eng.trigger_happy(duration=10.0)
    assert eng.current_mood() == Mood.HAPPY
    clk.advance(11.0)
    assert eng.current_mood() == Mood.CONTENT

    # Excited reaction
    eng.trigger_excited(duration=10.0)
    assert eng.current_mood() == Mood.EXCITED
    clk.advance(11.0)

    # Focused overrides idle
    eng.set_focus_active(True)
    assert eng.current_mood() == Mood.FOCUSED
    eng.set_focus_active(False)

    # Bored after 10 min idle
    clk.advance(10 * 60)
    assert eng.current_mood() == Mood.BORED

    # Sleepy after 25 min idle
    clk.advance(15 * 60)
    assert eng.current_mood() == Mood.SLEEPY

    # Interaction resets back to content
    eng.record_interaction()
    assert eng.current_mood() == Mood.CONTENT

    # Late night sleepy trigger
    now_holder[0] = datetime(2026, 12, 28, 23, 30, 0)
    clk.advance(95.0)
    assert eng.current_mood() == Mood.SLEEPY

    # Dizzy while PetState.DIZZY
    assert eng.current_mood(PetState.DIZZY) == Mood.DIZZY

    # Upset overrides everything and refuses games
    eng.trigger_upset()
    assert eng.is_upset is True
    assert eng.can_play_games is False
    assert eng.current_mood(PetState.DIZZY) == Mood.UPSET

    # Apology clears upset and triggers happy
    assert eng.apologize() is True
    assert eng.is_upset is False
    assert eng.can_play_games is True
    assert eng.current_mood() == Mood.HAPPY


def test_upset_persists_across_restart(tmp_path: Path) -> None:
    db_path = tmp_path / "upset.db"
    store1 = Storage(db_path)
    s1 = store1.load_settings()
    assert s1.is_upset is False
    s1.is_upset = True
    store1.save_settings(s1)
    store1.close()

    # Simulated restart
    store2 = Storage(db_path)
    try:
        s2 = store2.load_settings()
        assert s2.is_upset is True
        eng = MoodEngine(FakeClock(), is_upset=s2.is_upset)
        assert eng.current_mood() == Mood.UPSET
        assert eng.can_play_games is False

        eng.apologize()
        s2.is_upset = eng.is_upset
        store2.save_settings(s2)
        assert store2.load_settings().is_upset is False
    finally:
        store2.close()


def test_all_moods_have_varied_bilingual_lines() -> None:
    for mood in ALL_MOODS:
        lines = MOOD_LINES[mood]
        assert len(lines) >= 3
        for line in lines:
            assert line.en.strip()
            assert line.bn.strip()
    assert len(UPSET_GAME_REFUSAL_LINES) >= 3
