"""Time-of-day greetings and optional festival reactions (New Year, Pohela Boishakh, Eid)."""

from __future__ import annotations

import random
from datetime import date, datetime

from tinytufan.pet.dialogue import BilingualLine

TIME_GREETINGS: dict[str, tuple[BilingualLine, ...]] = {
    "morning": (
        BilingualLine("Good morning! Stretch those paws and let's start strong.", "সুপ্রভাত! একটু আড়মোড়া ভেঙে দারুণভাবে দিনটা শুরু করো।"),
        BilingualLine("Morning sunshine! Ready for a good day?", "সকালের মিষ্টি রোদ! আজকে দারুণ একটা দিন হোক।"),
    ),
    "afternoon": (
        BilingualLine("Good afternoon! Hope your day is going smoothly.", "শুভ অপরাহ্ন! আশা করি দিনটা ভালো কাটছে।"),
        BilingualLine("Afternoon check-in! Don't forget a sip of water.", "দুপুরের খোঁজখবর! একটু পানি খেতে ভুলো না।"),
    ),
    "evening": (
        BilingualLine("Good evening! Winding down or finishing strong?", "শুভ সন্ধ্যা! কাজ গুছিয়ে নিচ্ছো নাকি আরও একটু বাকি?"),
        BilingualLine("Cozy evening vibes on the screen.", "সন্ধ্যার সময়টা বেশ আরামদায়ক লাগছে!"),
    ),
    "night": (
        BilingualLine("Burning the midnight oil? Don't stay up too late!", "অনেক রাত হলো কিন্তু! খুব বেশি রাত জেগো না।"),
        BilingualLine("Quiet night hours... take it easy, buddy.", "রাতের নিরিবিলি সময়... একটু আরাম করো বন্ধু।"),
    ),
}

FESTIVAL_LINES: dict[str, BilingualLine] = {
    "new_year": BilingualLine(
        "Happy New Year! Wishing you awesome adventures ahead!",
        "হ্যাপি নিউ ইয়ার! নতুন বছরটা দারুণ কাটুক!",
    ),
    "pohela_boishakh": BilingualLine(
        "Shubho Noboborsho! Happy Pohela Boishakh!",
        "শুভ নববর্ষ! পহেলা বৈশাখের অনেক শুভেচ্ছা!",
    ),
    "eid": BilingualLine(
        "Eid Mubarak! Wishing you joy and tasty treats!",
        "ঈদ মোবারক! আনন্দ আর ভালো খাবারে ভরে উঠুক দিনটা!",
    ),
}


def time_period(now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 18:
        return "afternoon"
    if 18 <= hour < 22:
        return "evening"
    return "night"


def detect_festival(
    today: date | None = None,
    eid_date_iso: str = "",
) -> str | None:
    """Return festival key if today matches New Year, Pohela Boishakh, or configured Eid date."""
    d = today or date.today()
    if (d.month, d.day) == (1, 1):
        return "new_year"
    if (d.month, d.day) == (4, 14):
        return "pohela_boishakh"
    clean_eid = eid_date_iso.strip()
    if clean_eid:
        try:
            eid_d = date.fromisoformat(clean_eid)
            if d == eid_d:
                return "eid"
        except ValueError:
            pass
    return None


def pick_startup_greeting(
    now: datetime | None = None,
    festivals_enabled: bool = True,
    eid_date_iso: str = "",
    rng: random.Random | None = None,
) -> tuple[BilingualLine, str]:
    """Return (greeting_line, tag) where tag is festival key or time period."""
    dt = now or datetime.now()
    if festivals_enabled:
        fest = detect_festival(dt.date(), eid_date_iso=eid_date_iso)
        if fest is not None:
            return FESTIVAL_LINES[fest], fest
    period = time_period(dt)
    chooser = rng or random.Random()
    return chooser.choice(TIME_GREETINGS[period]), period


def greeting_mood_hint(tag: str) -> str:
    """Return a gentle startup animation cue for the greeting tag."""
    if tag in ("new_year", "pohela_boishakh", "eid"):
        return "celebrate"
    if tag == "morning":
        return "perk_up"
    if tag == "evening":
        return "cozy"
    if tag == "night":
        return "drowsy"
    return "neutral"
