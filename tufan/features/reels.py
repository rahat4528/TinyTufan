"""Daily Instagram Reels counter logic (PC Chrome native messaging + manual phone +1)."""

from __future__ import annotations

from datetime import datetime

from tufan.pet.dialogue import BilingualLine
from tufan.storage.database import AppSettings, Storage


def increment_and_check_limit(
    storage: Storage,
    settings: AppSettings,
    now: datetime | None = None,
    source: str = "phone",
) -> tuple[int, bool]:
    """Increment today's Reels count for ``source`` and return (new_total, should_nudge_limit).

    Updates ``settings.reels_limit_alerted_date`` when returning True so the limit
    nudge fires at most once per calendar day.
    """
    dt = now or datetime.now()
    today_iso = dt.date().isoformat()
    count = storage.adjust_reels_count(1, now=dt, source=source)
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


def check_existing_reels_limit(
    storage: Storage,
    settings: AppSettings,
    now: datetime | None = None,
) -> tuple[int, bool]:
    """Check whether today's total (including PC native-host updates) crossed the daily limit."""
    dt = now or datetime.now()
    today_iso = dt.date().isoformat()
    total = storage.get_reels_count(today_iso)
    if (
        settings.reels_counter_enabled
        and settings.reels_daily_limit > 0
        and total >= settings.reels_daily_limit
        and settings.reels_limit_alerted_date != today_iso
    ):
        settings.reels_limit_alerted_date = today_iso
        storage.save_settings(settings)
        return total, True
    return total, False


def build_reels_status_line(
    total: int,
    daily_limit: int,
    pc_count: int = 0,
    phone_count: int = 0,
    connected: bool | None = None,
) -> BilingualLine:
    """Return a concise bilingual bubble line for the current daily Reels count."""
    pc_part = f"PC {pc_count}" if (connected is None or connected or pc_count > 0) else "PC not connected"
    if daily_limit > 0:
        return BilingualLine(
            f"Instagram Reels today: {total} / {daily_limit} ({pc_part}, Phone {phone_count})",
            f"আজকে ইনস্টাগ্রাম রিলস: {total} / {daily_limit} (পিসি {pc_count}, ফোন {phone_count})",
        )
    return BilingualLine(
        f"Instagram Reels today: {total} ({pc_part}, Phone {phone_count})",
        f"আজকে ইনস্টাগ্রাম রিলস: {total} (পিসি {pc_count}, ফোন {phone_count})",
    )


def build_reels_limit_line(count: int, daily_limit: int) -> BilingualLine:
    """Return a gentle bilingual nudge once the daily Reels limit is reached."""
    return BilingualLine(
        f"Heads up: you've watched {count} Reels today (limit: {daily_limit}). Ready for a break?",
        f"সতর্কতা: আজকে {count}টি রিলস দেখা হয়ে গেছে (সীমা: {daily_limit})। একটু বিরতি নেবে?",
    )
