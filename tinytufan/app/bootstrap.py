"""Application bootstrap tying together single-instance guard, pet window, and tray."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from tinytufan import __app_name__
from tinytufan.app.single_instance import SingleInstanceGuard
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.tray import TrayController


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(__app_name__)
    app.setQuitOnLastWindowClosed(False)

    guard = SingleInstanceGuard(parent=app)
    if not guard.acquire():
        return 0

    window = PetWindow()
    tray = TrayController(parent=app)

    guard.activation_requested.connect(window.bring_to_front)
    tray.show_requested.connect(window.bring_to_front)

    def quit_app() -> None:
        window.stop_animation()
        tray.hide()
        window.close()
        guard.release()
        app.quit()

    tray.quit_requested.connect(quit_app)
    window.quit_requested.connect(quit_app)
    app.aboutToQuit.connect(guard.release)

    tray.show()
    window.show()
    window.start_animation()

    return app.exec()
