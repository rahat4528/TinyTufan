"""UI tests for SettingsWindow and end-to-end tray menu actions."""

from pathlib import Path

from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.settings_window import SettingsWindow


def test_settings_window_saves_to_sqlite(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "settings.db")
    try:
        win = SettingsWindow(store, AppSettings())
        qtbot.addWidget(win)

        win._focus_min.setValue(40)
        win._azure_region.setText("southeastasia")
        win._start_with_win.setChecked(True)

        with qtbot.waitSignal(win.settings_saved, timeout=1000):
            win._on_save()

        loaded = store.load_settings()
        assert loaded.focus_minutes == 40
        assert loaded.azure_speech_region == "southeastasia"
        assert loaded.start_with_windows is True
    finally:
        store.close()


def test_settings_window_add_and_delete_reminder(qtbot, tmp_path: Path) -> None:
    store = Storage(tmp_path / "reminders.db")
    try:
        win = SettingsWindow(store, AppSettings())
        qtbot.addWidget(win)

        win._reminder_text.setText("Stand up and stretch")
        win._on_add_reminder()
        assert win._reminder_list.count() == 1
        assert len(store.list_reminders()) == 1

        win._reminder_list.setCurrentRow(0)
        win._on_delete_reminder()
        assert win._reminder_list.count() == 0
        assert store.list_reminders() == []
    finally:
        store.close()
