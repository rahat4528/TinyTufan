"""Bilingual dialogue lines (English & Bangla) and apology matching.

Privacy rule: Bangla lines sent to Azure Speech NEVER include app or file names.
"""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class BilingualLine:
    en: str
    bn: str


GREETING_LINES = (
    BilingualLine("Hey there! Ready to chill or get things done?", "হ্যালো! আজকে কাজ করবে নাকি একটু আড্ডা দেবে?"),
    BilingualLine("Tufan is on duty. Keep your posture sharp!", "তুফান হাজির! সোজা হয়ে বসো, আমি আছি।"),
)

UPSET_LINES = (
    BilingualLine("Whoa! Hey, that made me dizzy. Say sorry!", "ওরে বাপ রে! মাথা ঘুরছে তো! আগে সরি বলো।"),
    BilingualLine("Hmph! Not cool. I'm staying grumpy until you apologize.", "হুঁহ! এটা ঠিক হয়নি। দুঃখিত না বলা পর্যন্ত রাগ ভাঙবে না।"),
)

FORGIVEN_LINES = (
    BilingualLine("Alright, apology accepted. Just be gentle next time!", "ঠিক আছে, মাফ করে দিলাম। পরের বার আস্তে করো!"),
    BilingualLine("Fair enough, we're cool again.", "আচ্ছা, আমরা আবার বন্ধু!"),
)

WATER_LINES = (
    BilingualLine("Water break! Take a sip and stretch for a second.", "পানি খাওয়ার সময় হয়েছে! একটু পানি খেয়ে নাও।"),
    BilingualLine("Hydration check, buddy. Drink some water!", "এক গ্লাস পানি খেয়ে নাও, শরীর ভালো থাকবে!"),
)

FOCUS_START_LINES = (
    BilingualLine("Focus mode on. I'll guard your screen quietly!", "ফোকাস টাইম শুরু! মন দিয়ে কাজ করো, আমি পাহারা দিচ্ছি।"),
)

FOCUS_BREAK_LINES = (
    BilingualLine("Nice work! Time for a short break.", "দারুণ কাজ করেছো! এখন একটু বিরতি নাও।"),
)

BATTERY_LOW_LINES = (
    BilingualLine("Battery is getting low. Plug in the charger soon!", "ব্যাটারি কমে যাচ্ছে! তাড়াতাড়ি চার্জার লাগাও।"),
)

BATTERY_FULL_LINES = (
    BilingualLine("Battery hit 100%! You can unplug the charger now.", "ব্যাটারি ১০০% হয়ে গেছে! এখন চার্জার খুলে ফেলতে পারো।"),
)

# Generic privacy-safe app-category comments (never include process or file names in Bangla!)
APP_CATEGORY_COMMENTS: dict[str, tuple[BilingualLine, ...]] = {
    "code": (
        BilingualLine("Coding session detected. Ship something awesome!", "কোডিং চলছে! দারুণ কিছু বানিয়ে ফেলো।"),
        BilingualLine("Remember to blink while hunting bugs.", "বাগ খুঁজতে গিয়ে চোখ বিশ্রাম দিতে ভুলো না!"),
    ),
    "browser": (
        BilingualLine("Deep down the browser rabbit hole?", "ব্রাউজারে অনেকক্ষণ ধরে আছো, সব ঠিক আছে তো?"),
    ),
    "media": (
        BilingualLine("Enjoy the break! I'm hanging out right here.", "উপভোগ করো! আমি এখানেই বসে দেখছি।"),
    ),
    "chat": (
        BilingualLine("Catching up with folks? Keep it friendly.", "বন্ধুদের সাথে কথা চলছে? ভালো লাগছে!"),
    ),
    "terminal": (
        BilingualLine("Terminal wizard mode activated!", "টার্মিনালে একদম প্রো মোড অন!"),
    ),
    "default": (
        BilingualLine("Staying focused? Let me know if you want a quick game.", "মন দিয়ে কাজ করছো? ইচ্ছা হলে একটা গেম খেলতে পারো।"),
    ),
}

_PROCESS_CATEGORIES = {
    "code.exe": "code",
    "devenv.exe": "code",
    "pycharm64.exe": "code",
    "cursor.exe": "code",
    "chrome.exe": "browser",
    "msedge.exe": "browser",
    "firefox.exe": "browser",
    "brave.exe": "browser",
    "vlc.exe": "media",
    "spotify.exe": "media",
    "mpv.exe": "media",
    "discord.exe": "chat",
    "telegram.exe": "chat",
    "slack.exe": "chat",
    "whatsapp.exe": "chat",
    "windowsterminal.exe": "terminal",
    "powershell.exe": "terminal",
    "cmd.exe": "terminal",
    "wt.exe": "terminal",
}


def pick_line(lines: tuple[BilingualLine, ...], rng: random.Random | None = None) -> BilingualLine:
    chooser = rng or random.Random()
    return chooser.choice(lines)


def pick_app_comment(process_name: str, rng: random.Random | None = None) -> BilingualLine:
    """Choose a comment based only on the active app's process category.

    The raw process name is never interpolated into Bangla (or English) text.
    """
    category = _PROCESS_CATEGORIES.get(process_name.strip().lower(), "default")
    return pick_line(APP_CATEGORY_COMMENTS[category], rng)


def is_apology_text(text: str) -> bool:
    """Return True when the user types 'sorry' or 'দুঃখিত'."""
    import re

    normalized = text.strip().lower()
    if "দুঃখিত" in normalized:
        return True
    words = re.findall(r"[a-z]+", normalized)
    return "sorry" in words


def select_display_text(line: BilingualLine, language: str) -> str:
    """Format a bilingual line for the speech bubble."""
    lang = language.lower()
    if lang == "en":
        return line.en
    if lang == "bn":
        return line.bn
    return f"{line.en}\n{line.bn}"
