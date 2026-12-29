"""Tiny always-on-top privacy indicator pill shown whenever Tufan's webcam monitor is active."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from tufan.ui.theme import BG_DARK, BG_LIGHT, CREAM, INK, RED, danger_button_style


class CameraIndicatorBar(QWidget):
    """Displays 'CAM ON · Local' with a one-click Off button whenever webcam capture runs."""

    turn_off_requested = Signal()

    def __init__(self, dark_mode: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Tufan Camera Indicator")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        bg = BG_DARK if dark_mode else BG_LIGHT
        fg = CREAM if dark_mode else INK
        self.setStyleSheet(
            f"CameraIndicatorBar {{ background: {bg}; border: 2px solid {RED}; border-radius: 10px; }}"
            f"QLabel {{ color: {fg}; font-weight: 700; background: transparent; }}"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 4, 8, 4)
        row.setSpacing(8)
        dot = QLabel("● CAM ON (Local only)", self)
        off_btn = QPushButton("Off", self)
        off_btn.setStyleSheet(danger_button_style())
        off_btn.clicked.connect(self.turn_off_requested.emit)
        row.addWidget(dot)
        row.addWidget(off_btn)

    def place_top_right(self) -> None:
        self.adjustSize()
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        self.move(avail.right() - self.width() - 12, avail.top() + 12)
