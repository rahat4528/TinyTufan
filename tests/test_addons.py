"""Tests for add-on items: damaged-settings repair, reset keeping data, tray reset, guide, reduced motion."""

from tinytufan.pet.animation import CatAnimator
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.first_run_dialog import FirstRunDialog
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.tray import TrayController


def test_damaged_settings_repaired_without_losing_data(tmp_path) -> None:
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        storage.add_reminder("Keep me", "2027-01-01T10:00:00")
        storage.add_todo("Keep this task")
        storage.add_deadline("Keep exam", "2027-02-01")
        with storage._conn:
            storage._conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('pet_scale', 'not_a_num')")
            storage._conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('voice_volume', '999')")
            storage._conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('language', 'klingon')")
            storage._conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('reduced_motion', 'maybe')")

        loaded = storage.load_settings()
        assert loaded.pet_scale == 100
        assert loaded.voice_volume == 90
        assert loaded.language == "both"
        assert loaded.reduced_motion is False
        assert set(storage.repaired_settings) >= {"pet_scale", "voice_volume", "language", "reduced_motion"}

        # User data completely untouched!
        assert len(storage.list_reminders()) == 1
        assert len(storage.list_todos()) == 1
        assert len(storage.list_deadlines()) == 1

        # Reset settings keeps all user data too
        reset = storage.reset_settings_keep_data(keep_first_run_done=True)
        assert reset.language == "both"
        assert reset.first_run_done is True
        assert len(storage.list_reminders()) == 1
        assert len(storage.list_todos()) == 1
        assert len(storage.list_deadlines()) == 1
    finally:
        storage.close()


def test_reduced_motion_calms_animation(qtbot) -> None:
    normal = CatAnimator()
    calm = CatAnimator(reduced_motion=True)
    for _ in range(10):
        fn = normal.advance(0.1)
        fc = calm.advance(0.1)
    assert abs(fc.breath_offset) < abs(fn.breath_offset)
    assert abs(fc.tail_angle) < abs(fn.tail_angle)
    calm.trigger_squash(1.0)
    assert calm.advance(0.016).squash_x <= 1.05

    win = PetWindow()
    qtbot.addWidget(win)
    win.set_reduced_motion(True)
    assert win.animator.reduced_motion is True
    assert win._timer.interval() >= 60


def test_tray_bring_back_and_first_run_guide(qtbot) -> None:
    tray = TrayController()
    labels = [a.text() for a in tray.menu.actions() if not a.isSeparator()]
    assert "Bring Tufan back (reset position)" in labels

    with qtbot.waitSignal(tray.reset_position_requested, timeout=1000):
        next(a for a in tray.menu.actions() if a.text() == "Bring Tufan back (reset position)").trigger()

    dlg = FirstRunDialog()
    qtbot.addWidget(dlg)
    assert dlg.windowTitle() == "Welcome to TinyTufan!"
