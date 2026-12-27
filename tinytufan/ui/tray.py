"""System tray icon and menu for TinyTufan."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRectF, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from tinytufan.pet.animation import CatAnimator
from tinytufan.pet.cat_painter import CatPainter


def build_tray_icon(size: int = 64) -> QIcon:
    """Render a crisp miniature Tufan icon programmatically (no missing asset risk)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    frame = CatAnimator().current_frame()
    # Slight zoom so Tufan reads clearly inside the 16–32 px system tray slot.
    target = QRectF(-size * 0.14, -size * 0.05, size * 1.28, size * 1.48)
    CatPainter().paint(painter, target, frame)
    painter.end()

    return QIcon(pixmap)


class TrayController(QObject):
    """Owns the system tray icon and ensures Tufan can always be restored or quit."""

    show_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tray = QSystemTrayIcon(build_tray_icon(), self)
        self._tray.setToolTip("TinyTufan")

        self._menu = QMenu()
        self._show_action = QAction("Show Tufan", self._menu)
        self._show_action.triggered.connect(self.show_requested.emit)
        self._menu.addAction(self._show_action)

        self._menu.addSeparator()

        self._quit_action = QAction("Quit TinyTufan", self._menu)
        self._quit_action.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(self._quit_action)

        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)

    @property
    def icon(self) -> QSystemTrayIcon:
        return self._tray

    @property
    def menu(self) -> QMenu:
        return self._menu

    def show(self) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_requested.emit()
