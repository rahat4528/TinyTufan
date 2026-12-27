"""Tests for To-Do list CRUD/UI and Focus Statistics daily & weekly charts."""

from datetime import datetime, timedelta
from pathlib import Path

from tinytufan.storage.database import Storage
from tinytufan.ui.stats_dialog import StatsDialog
from tinytufan.ui.todo_dialog import TodoDialog


def test_todos_and_focus_stats_storage(tmp_path: Path) -> None:
    store = Storage(tmp_path / "stats.db")
    try:
        t1 = store.add_todo("Finish report")
        assert len(store.list_todos(include_completed=False)) == 1
        store.set_todo_completed(t1.id, True)
        assert store.list_todos(include_completed=False) == []
        store.delete_todo(t1.id)
        assert store.list_todos() == []

        today = datetime(2026, 12, 28, 15, 0, 0)
        store.record_focus_session(25, ended_at=today)
        store.record_focus_session(30, ended_at=today - timedelta(days=2))
        daily = store.focus_minutes_by_day(days=7, today=today)
        assert len(daily) == 7
        assert daily[-1][1] == 25
        assert sum(m for _, m in daily) == 55
    finally:
        store.close()


def test_todo_and_stats_dialogs_render(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "ui.db")
    try:
        store.add_todo("Read docs")
        store.record_focus_session(25)

        todo_dlg = TodoDialog(store)
        qtbot.addWidget(todo_dlg)
        assert todo_dlg.list_widget.count() == 1

        stats_dlg = StatsDialog(store)
        qtbot.addWidget(stats_dlg)
        stats_dlg.show()
        assert "25 min" in stats_dlg._summary.text()
        stats_dlg.close()
    finally:
        store.close()
