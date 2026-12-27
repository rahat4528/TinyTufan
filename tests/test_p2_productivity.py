"""Tests for P2 polish: dark-mode stats chart, to-do counters/clear-done, adjustable health breaks."""

from __future__ import annotations

from pathlib import Path

from tinytufan.features.scheduler import FeatureScheduler
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.stats_dialog import StatsDialog
from tinytufan.ui.todo_dialog import TodoDialog


def test_todo_dialog_counts_and_clear_done(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "p2_todo.db")
    try:
        dlg = TodoDialog(store, dark_mode=True)
        qtbot.addWidget(dlg)
        assert "No tasks yet" in dlg._count_label.text()

        t1 = store.add_todo("Task A")
        store.add_todo("Task B")
        store.set_todo_completed(t1.id, True)
        dlg.refresh()
        assert "1 open" in dlg._count_label.text()
        assert "1 done" in dlg._count_label.text()

        dlg._on_clear_done()
        remaining = store.list_todos(include_completed=True)
        assert [t.text for t in remaining] == ["Task B"]
    finally:
        store.close()


def test_stats_dialog_renders_in_dark_mode(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "p2_stats.db")
    try:
        store.record_focus_session(25)
        dlg = StatsDialog(store, dark_mode=True)
        qtbot.addWidget(dlg)
        assert dlg._chart._dark_mode is True
        dlg.show()
        dlg.repaint()
        dlg.close()
    finally:
        store.close()


def test_health_breaks_respect_off_switches_and_custom_intervals() -> None:
    t = [0.0]
    cfg = AppSettings(
        water_enabled=False,
        eye_break_enabled=True,
        eye_break_minutes=10,
        posture_break_enabled=False,
    )
    sched = FeatureScheduler(cfg, clock=lambda: t[0])
    fired = []
    for _ in range(12):
        t[0] += 60.0
        fired.extend(e.kind for e in sched.poll())
    assert "eye_break" in fired
    assert "water" not in fired
    assert "posture_break" not in fired
