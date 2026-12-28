"""System tray icon and menu for TinyTufan."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRectF, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from tinytufan.pet.rooster_animation import RoosterAnimator
from tinytufan.pet.rooster_painter import RoosterPainter


def build_tray_icon(size: int = 64) -> QIcon:
    """Render a crisp miniature Deshi rooster tray icon programmatically."""
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    frame = RoosterAnimator().advance(0.3)
    target = QRectF(-size * 0.08, -size * 0.04, size * 1.16, size * 1.24)
    RoosterPainter().paint(painter, target, frame)
    painter.end()

    return QIcon(pixmap)


class TrayController(QObject):
    """Owns the system tray icon and ensures Tufan can always be restored, configured, or quit."""

    show_requested = Signal()
    reset_position_requested = Signal()
    click_through_toggled = Signal(bool)
    dnd_toggled = Signal(bool)
    settings_requested = Signal()
    todo_requested = Signal()
    stats_requested = Signal()
    focus_toggle_requested = Signal()
    game_requested = Signal(str)
    study_mode_requested = Signal()
    study_exit_requested = Signal()
    study_refocus_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._study_mode = False
        self._tray = QSystemTrayIcon(build_tray_icon(), self)
        self._tray.setToolTip("TinyTufan")

        self._menu = QMenu()
        self._show_action = QAction("Show Deshi Rooster", self._menu)
        self._show_action.triggered.connect(self.show_requested.emit)
        self._menu.addAction(self._show_action)

        self._reset_pos_action = QAction("Bring back (reset position)", self._menu)
        self._reset_pos_action.triggered.connect(self.reset_position_requested.emit)
        self._menu.addAction(self._reset_pos_action)

        self._study_refocus_action = QAction("Bring PDF to Front", self._menu)
        self._study_refocus_action.triggered.connect(self.study_refocus_requested.emit)
        self._study_refocus_action.setVisible(False)
        self._menu.addAction(self._study_refocus_action)

        self._study_action = QAction("Start Study Mode...", self._menu)
        self._study_action.triggered.connect(self._on_study_action)
        self._menu.addAction(self._study_action)

        games_menu = self._menu.addMenu("Games")
        self._games_menu_action = games_menu.menuAction()
        for key, label in (
            ("rps", "Rock Paper Scissors"),
            ("guess", "Guess My Number"),
            ("catch", "Catch Me!"),
        ):
            act = QAction(label, games_menu)
            act.triggered.connect(lambda _=False, k=key: self.game_requested.emit(k))
            games_menu.addAction(act)

        self._click_through_action = QAction("Click-through mode", self._menu)
        self._click_through_action.setCheckable(True)
        self._click_through_action.toggled.connect(self.click_through_toggled.emit)
        self._menu.addAction(self._click_through_action)

        self._dnd_action = QAction("Do Not Disturb", self._menu)
        self._dnd_action.setCheckable(True)
        self._dnd_action.toggled.connect(self.dnd_toggled.emit)
        self._menu.addAction(self._dnd_action)

        self._focus_action = QAction("Start Focus Timer", self._menu)
        self._focus_action.triggered.connect(self.focus_toggle_requested.emit)
        self._menu.addAction(self._focus_action)

        todo_action = QAction("To-Do List", self._menu)
        todo_action.triggered.connect(self.todo_requested.emit)
        self._menu.addAction(todo_action)

        stats_action = QAction("Focus Statistics", self._menu)
        stats_action.triggered.connect(self.stats_requested.emit)
        self._menu.addAction(stats_action)

        settings_action = QAction("Settings && Reminders...", self._menu)
        settings_action.triggered.connect(self.settings_requested.emit)
        self._menu.addAction(settings_action)

        self._menu.addSeparator()

        self._quit_action = QAction("Quit TinyTufan", self._menu)
        self._quit_action.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(self._quit_action)

        self._lockable_actions = (
            self._show_action,
            self._reset_pos_action,
            self._games_menu_action,
            self._click_through_action,
            self._dnd_action,
            self._focus_action,
            todo_action,
            stats_action,
            settings_action,
            self._quit_action,
        )

        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)

    @property
    def icon(self) -> QSystemTrayIcon:
        return self._tray

    @property
    def menu(self) -> QMenu:
        return self._menu

    def set_focus_active(self, active: bool) -> None:
        self._focus_action.setText("Stop Focus Timer" if active else "Start Focus Timer")

    def set_click_through(self, enabled: bool) -> None:
        self._click_through_action.blockSignals(True)
        self._click_through_action.setChecked(bool(enabled))
        self._click_through_action.blockSignals(False)

    def set_dnd(self, enabled: bool) -> None:
        self._dnd_action.blockSignals(True)
        self._dnd_action.setChecked(bool(enabled))
        self._dnd_action.blockSignals(False)

    def set_study_mode(self, enabled: bool) -> None:
        """Disable distracting tray actions while Study Mode is active."""
        self._study_mode = bool(enabled)
        for act in self._lockable_actions:
            act.setEnabled(not self._study_mode)
        self._study_refocus_action.setVisible(self._study_mode)
        self._study_action.setText("Exit Study Mode..." if self._study_mode else "Start Study Mode...")

    def _on_study_action(self) -> None:
        if self._study_mode:
            self.study_exit_requested.emit()
        else:
            self.study_mode_requested.emit()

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
            if self._study_mode:
                self.study_refocus_requested.emit()
            else:
                self.show_requested.emit()
