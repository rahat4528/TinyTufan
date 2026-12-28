"""Exam and deadline countdown nudge logic (7, 3, 1, and 0 days before)."""

from __future__ import annotations

from datetime import date

from tinytufan.storage.database import Deadline

NUDGE_MILESTONES: tuple[int, ...] = (7, 3, 1, 0)


def days_remaining(due_date_iso: str, today: date | None = None) -> int | None:
    """Return integer days from ``today`` until ``due_date_iso`` (negative if overdue)."""
    try:
        due = date.fromisoformat(due_date_iso.strip()[:10])
    except ValueError:
        return None
    ref = today or date.today()
    return (due - ref).days


def parse_nudged_days(raw: str) -> set[int]:
    result: set[int] = set()
    for part in raw.split(","):
        clean = part.strip()
        if not clean:
            continue
        try:
            result.add(int(clean))
        except ValueError:
            pass
    return result


def check_deadline_nudges(
    deadlines: list[Deadline],
    today: date | None = None,
) -> list[tuple[Deadline, int]]:
    """Return [(deadline, days_left), ...] for milestones not yet nudged."""
    ref = today or date.today()
    due_nudges: list[tuple[Deadline, int]] = []
    for d in deadlines:
        if d.completed:
            continue
        left = days_remaining(d.due_date, ref)
        if left is None:
            continue
        if left in NUDGE_MILESTONES:
            already = parse_nudged_days(d.nudged_days)
            if left not in already:
                due_nudges.append((d, left))
    return due_nudges


def format_countdown_label(due_date_iso: str, today: date | None = None) -> str:
    left = days_remaining(due_date_iso, today)
    if left is None:
        return due_date_iso
    if left < 0:
        return f"Overdue ({abs(left)}d ago)"
    if left == 0:
        return "TODAY!"
    if left == 1:
        return "1 day left"
    return f"{left} days left"
