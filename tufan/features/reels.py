"""Manual daily Instagram Reels counter logic (zero scraping, zero telemetry)."""

from __future__ import annotations

from datetime import datetime

from tufan.pet.dialogue import BilingualLine
from tufan.storage.database import AppSettings, Storage


def increment_and_check_limit(
    storage: Storage,
    settings: AppSettings,
    now: datetime | None = None,
) -> tuple[int, bool]:
    """Increment today's Reels count and return (new_count, should_nudge_limit).

    Updates ``settings.reels_limit_alerted_date`` when returning True so the limit
    nudge fires at most once per calendar day.
    """
    dt = now or datetime.now()
    today_iso = dt.date().isoformat()
    count = storage.adjust_reels_count(1, now=dt)
    if (
        settings.reels_counter_enabled
        and settings.reels_daily_limit > 0
        and count >= settings.reels_daily_limit
        and settings.reels_limit_alerted_date != today_iso
    ):
        settings.reels_limit_alerted_date = today_iso
        storage.save_settings(settings)
        return count, True
    return count, False


def build_reels_status_line(count: int, daily_limit: int) -> BilingualLine:
    """Return a concise bilingual bubble line for the current daily Reels count."""
    if daily_limit > 0:
        return BilingualLine(
            f"Instagram Reels today: {count} / {daily_limit}",
            f"আজকে ইনস্টাগ্রাম রিলস: {count} / {daily_limit}",
        )
    return BilingualLine(
        f"Instagram Reels today: {count}",
        f"আজকে ইনস্টাগ্রাম রিলস: {count}",
    )


def build_reels_limit_line(count: int, daily_limit: int) -> BilingualLine:
    """Return a gentle bilingual nudge once the daily Reels limit is reached."""
    return BilingualLine(
        f"Heads up: you've watched {count} Reels today (limit: {daily_limit}). Ready for a break?",
        f"সতর্কতা: আজকে {count}টি রিলস দেখা হয়ে গেছে (সীমা: {daily_limit})। একটু বিরতি নেবে?",
    )
