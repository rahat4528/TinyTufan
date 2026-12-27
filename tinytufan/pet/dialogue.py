"""Bilingual dialogue lines (English & Bangla) and apology matching.

Privacy rule: Bangla lines sent to Azure Speech NEVER include app or file names.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from tinytufan.pet.moods import Mood


@dataclass(frozen=True)
class BilingualLine:
    en: str
    bn: str


GREETING_LINES = (
    BilingualLine("Hey there! Ready to chill or get things done?", "হ্যালো! আজকে কাজ করবে নাকি একটু আড্ডা দেবে?"),
    BilingualLine("Tufan is on duty. Keep your posture sharp!", "তুফান হাজির! সোজা হয়ে বসো, আমি আছি।"),
    BilingualLine("Good to see you! Let's make today count.", "দেখে ভালো লাগলো! চলো আজকের দিনটা দারুণ করি।"),
)

UPSET_LINES = (
    BilingualLine("Whoa! Hey, that made me dizzy. Say sorry!", "ওরে বাপ রে! মাথা ঘুরছে তো! আগে সরি বলো।"),
    BilingualLine("Hmph! Not cool. I'm staying grumpy until you apologize.", "হুঁহ! এটা ঠিক হয়নি। দুঃখিত না বলা পর্যন্ত রাগ ভাঙবে না।"),
    BilingualLine("Seriously? I tumbled right off my spot. An apology would help!", "সত্যি বলছি, একেবারে গড়িয়ে পড়লাম! একটু সরি বলো না।"),
)

UPSET_GAME_REFUSAL_LINES = (
    BilingualLine("No games while I'm upset! Say sorry first.", "আমি রাগ করে আছি, এখন কোনো গেম নেই! আগে সরি বলো।"),
    BilingualLine("Hmph, I'm not playing until you type sorry or দুঃখিত.", "হুঁহ, দুঃখিত না বলা পর্যন্ত আমি খেলবো না।"),
    BilingualLine("Still waiting on that apology before we play.", "খেলার আগে আমার সরিটা কই?"),
)

FORGIVEN_LINES = (
    BilingualLine("Alright, apology accepted. Just be gentle next time!", "ঠিক আছে, মাফ করে দিলাম। পরের বার আস্তে করো!"),
    BilingualLine("Fair enough, we're cool again.", "আচ্ছা, আমরা আবার বন্ধু!"),
    BilingualLine("Thanks for saying sorry. Ears perked, mood restored!", "সরি বলার জন্য ধন্যবাদ। এবার মন একদম ভালো!"),
)

WATER_LINES = (
    BilingualLine("Water break! Take a sip and stretch for a second.", "পানি খাওয়ার সময় হয়েছে! একটু পানি খেয়ে নাও।"),
    BilingualLine("Hydration check, buddy. Drink some water!", "এক গ্লাস পানি খেয়ে নাও, শরীর ভালো থাকবে!"),
    BilingualLine("Quick sip of water keeps the brain sharp.", "একটু পানি খেয়ে নাও, মাথাটা ফ্রেশ লাগবে।"),
)

FOCUS_START_LINES = (
    BilingualLine("Focus mode on. I'll guard your screen quietly!", "ফোকাস টাইম শুরু! মন দিয়ে কাজ করো, আমি পাহারা দিচ্ছি।"),
    BilingualLine("Locked in! Let's crush this session.", "মনোযোগ একদম সেট! চলো দারুণভাবে শেষ করি।"),
    BilingualLine("Deep work time. I'll keep watch.", "কাজের সময়! আমি চুপচাপ পাশে আছি।"),
)

FOCUS_BREAK_LINES = (
    BilingualLine("Nice work! Time for a short break.", "দারুণ কাজ করেছো! এখন একটু বিরতি নাও।"),
    BilingualLine("Timer's up! Stand up and rest your eyes.", "সময় শেষ! একটু উঠে দাঁড়িয়ে চোখ বিশ্রাম দাও।"),
    BilingualLine("Session complete. Grab a stretch!", "সেশন শেষ! একটু হাত-পা ছড়িয়ে নাও।"),
)

BATTERY_LOW_LINES = (
    BilingualLine("Battery is getting low. Plug in the charger soon!", "ব্যাটারি কমে যাচ্ছে! তাড়াতাড়ি চার্জার লাগাও।"),
    BilingualLine("Power alert! Better grab that charger.", "চার্জ কম! এখনই চার্জার লাগানো ভালো।"),
    BilingualLine("Running low on juice—don't lose your work!", "চার্জ প্রায় শেষ, কাজটা সেভ করে চার্জ দাও!"),
)

BATTERY_FULL_LINES = (
    BilingualLine("Battery hit 100%! You can unplug the charger now.", "ব্যাটারি ১০০% হয়ে গেছে! এখন চার্জার খুলে ফেলতে পারো।"),
    BilingualLine("Fully charged and ready to roll!", "ফুল চার্জ হয়ে গেছে! চার্জার খুলে রাখতে পারো।"),
    BilingualLine("100% power! Save the battery health and unplug.", "১০০% চার্জ! ব্যাটারি ভালো রাখতে এখন খুলে দাও।"),
)

EYE_BREAK_LINES = (
    BilingualLine("Eye break! Look 20 feet away for 20 seconds.", "চোখের বিশ্রাম! ২০ সেকেন্ড দূরের দিকে তাকাও।"),
    BilingualLine("Give your eyes a quick rest and blink a few times.", "চোখ দুটোকে একটু আরাম দাও, কয়েকবার পলক ফেলো।"),
)

POSTURE_BREAK_LINES = (
    BilingualLine("Posture check! Drop your shoulders and sit tall.", "সোজা হয়ে বসো! কাঁধ দুটো একটু রিল্যাক্স করো।"),
    BilingualLine("Quick stretch time! Uncurl your back.", "একটু স্ট্রেচ করে নাও, পিঠ সোজা রাখো।"),
)

FEED_LINES = (
    BilingualLine("Nom nom! Best fish treat ever!", "মজা করে খেলাম! দারুণ ট্রিট!"),
    BilingualLine("Mmm, tasty! Thanks, buddy.", "ওয়াও, খুব মজার! ধন্যবাদ বন্ধু।"),
)

PET_LINES = (
    BilingualLine("Purrr... right behind the ears!", "খুব আরাম লাগছে... কানের পেছনটায় দারুণ!"),
    BilingualLine("Hey, that feels nice. More please!", "আহা, দারুণ লাগছে! আরও একটু আদর করো!"),
)

WINDOW_FALL_LINES = (
    BilingualLine("Hey! My window moved!", "আরে! আমার জানালাটা সরে গেলো!"),
    BilingualLine("Whoa, floor disappeared!", "ওরে, নিচের জায়গাটা চলে গেলো!"),
)

MOOD_LINES: dict[Mood, tuple[BilingualLine, ...]] = {
    Mood.HAPPY: (
        BilingualLine("Feeling awesome today!", "আজকে মনটা দারুণ ভালো!"),
        BilingualLine("Good vibes only. Purring on the inside!", "দারুণ লাগছে! একদম খুশি খুশি।"),
        BilingualLine("Life's good on this perch.", "এখানে বসে বেশ আরাম লাগছে!"),
    ),
    Mood.BORED: (
        BilingualLine("Kind of quiet over here... wanna play a game?", "এখানে বেশ বোরিং লাগছে... একটা গেম খেলবে নাকি?"),
        BilingualLine("I've counted my whiskers twice already.", "আমি তো বসে বসে গোঁফও দুবার গুনে ফেললাম!"),
        BilingualLine("Anything fun happening? Just swinging my legs.", "নতুন কিছু হচ্ছে? আমি শুধু পা দোলাচ্ছি।"),
    ),
    Mood.SLEEPY: (
        BilingualLine("Yaaawn... my eyelids feel heavy.", "হাই... চোখ দুটো একদম জড়িয়ে আসছে।"),
        BilingualLine("Maybe just a tiny catnap...", "একটু ছোট্ট ঘুম দিলে কেমন হয়..."),
        BilingualLine("Getting late, huh? Rest up soon.", "বেশ রাত হলো তো, এবার একটু বিশ্রাম নাও।"),
    ),
    Mood.EXCITED: (
        BilingualLine("Whoa, let's go! That was awesome!", "ওয়াও, দারুণ! চলো শুরু করা যাক!"),
        BilingualLine("Energy level: maximum zoomies!", "এনার্জি একদম টপে! তুফান প্রস্তুত!"),
        BilingualLine("Oh yes, this is my favorite part!", "দারুণ ব্যাপার! আমার সবচেয়ে পছন্দের সময়!"),
    ),
    Mood.FOCUSED: (
        BilingualLine("Laser focus mode engaged.", "একদম মনোযোগী মোড চালু!"),
        BilingualLine("Shh... deep thoughts in progress.", "চুপ... এখন গভীর কাজের সময়।"),
        BilingualLine("Eyes on the goal. We got this.", "লক্ষ্য একদম পরিষ্কার! আমরা পারবো।"),
    ),
    Mood.DIZZY: (
        BilingualLine("Whoa... the whole screen is spinning...", "ওরে... পুরো স্ক্রিনটাই ঘুরছে তো..."),
        BilingualLine("I see three mice and two taskbars...", "সবকিছু ডাবল দেখছি রে..."),
        BilingualLine("Give me a second to find which way is up!", "একটু দাঁড়াও, মাথাটা ঠিক হতে দাও!"),
    ),
    Mood.UPSET: UPSET_LINES,
    Mood.CONTENT: GREETING_LINES,
}

APP_CATEGORY_COMMENTS: dict[str, tuple[BilingualLine, ...]] = {
    "code": (
        BilingualLine("Coding session detected. Ship something awesome!", "কোডিং চলছে! দারুণ কিছু বানিয়ে ফেলো।"),
        BilingualLine("Remember to blink while hunting bugs.", "বাগ খুঁজতে গিয়ে চোখ বিশ্রাম দিতে ভুলো না!"),
        BilingualLine("Clean code today, happy future you tomorrow.", "আজকে পরিষ্কার কোড লিখলে কালকে আরাম পাবে!"),
    ),
    "browser": (
        BilingualLine("Deep down the browser rabbit hole?", "ব্রাউজারে অনেকক্ষণ ধরে আছো, সব ঠিক আছে তো?"),
        BilingualLine("Too many tabs open? No judgment here.", "অনেক ট্যাব খোলা নাকি? সমস্যা নেই, আমি দেখছি!"),
    ),
    "media": (
        BilingualLine("Enjoy the break! I'm hanging out right here.", "উপভোগ করো! আমি এখানেই বসে দেখছি।"),
        BilingualLine("Good vibes—don't forget to grab a sip of water.", "মজা করো! মাঝে একটু পানি খেয়ে নিও।"),
    ),
    "chat": (
        BilingualLine("Catching up with folks? Keep it friendly.", "বন্ধুদের সাথে কথা চলছে? ভালো লাগছে!"),
    ),
    "terminal": (
        BilingualLine("Terminal wizard mode activated!", "টার্মিনালে একদম প্রো মোড অন!"),
        BilingualLine("Command line hero at work.", "কমান্ড লাইনে দারুণ কাজ চলছে!"),
    ),
    "default": (
        BilingualLine("Staying focused? Let me know if you want a quick game.", "মন দিয়ে কাজ করছো? ইচ্ছা হলে একটা গেম খেলতে পারো।"),
        BilingualLine("Right here if you need a break.", "একটু বিরতি লাগলে আমি আছি!"),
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


def pick_mood_line(mood: Mood, rng: random.Random | None = None) -> BilingualLine:
    return pick_line(MOOD_LINES.get(mood, GREETING_LINES), rng)


def pick_app_comment(process_name: str, rng: random.Random | None = None) -> BilingualLine:
    """Choose a comment based only on the active app's process category."""
    category = _PROCESS_CATEGORIES.get(process_name.strip().lower(), "default")
    return pick_line(APP_CATEGORY_COMMENTS[category], rng)


def is_apology_text(text: str) -> bool:
    """Return True when the user types 'sorry' or 'দুঃখিত'."""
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
