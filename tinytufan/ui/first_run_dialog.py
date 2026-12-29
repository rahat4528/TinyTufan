"""Short first-run quick-start guide for the Bangladeshi Deshi Rooster desktop pet."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from tinytufan.ui.speech_bubble import choose_bilingual_font
from tinytufan.ui.theme import dialog_stylesheet


class FirstRunDialog(QDialog):
    """Concise welcome card covering dragging, menu, apologizing, language, and real WAV audio."""

    def __init__(self, parent: QWidget | None = None, dark_mode: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle("Welcome to Tufan!")
        self.setMinimumWidth(420)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        self.setFont(choose_bilingual_font(9))

        heading = QLabel("Quick 20-second guide:", self)
        heading.setStyleSheet("font-weight: bold; font-size: 13px;")

        tips = QLabel(
            "• <b>Drag & perch:</b> Drag the rooster anywhere. If lost, right-click the "
            "tray icon → <b>Bring back (reset position)</b>.<br><br>"
            "• <b>Simple menu:</b> Right-click for <b>Crow now!</b>, <b>Play</b>, "
            "<b>Productivity</b>, and <b>Settings</b> — with <b>Mute</b>, <b>Hide</b>, "
            "and <b>Quit</b> right at top level.<br><br>"
            "• <b>Apologizing:</b> Double-clicking while perched makes him tumble and get upset. "
            "Choose <b>Say sorry</b> or type <b>sorry</b> / <b>দুঃখিত</b>.<br><br>"
            "• <b>Real rooster sounds:</b> 5 Public Domain starter WAVs are included "
            "(<code>crow_1..2</code>, <code>cluck_1..2</code>, <code>alarm_1</code>). "
            "Open <b>Settings → Sound → Open rooster-sounds Folder</b> anytime to swap in your own "
            "Deshi rooster recordings. Zero synthetic or cartoon sounds are used.<br><br>"
            "• <b>Real photo (optional):</b> Drop a transparent PNG named "
            "<code>rooster-photo.png</code> into <code>%APPDATA%\\TinyTufan\\</code>.<br><br>"
            "• <b>Shortcut:</b> Press <b>Ctrl+Alt+T</b> anytime to hide or call him back.",
            self,
        )
        tips.setWordWrap(True)

        ok_btn = QPushButton("Got it!", self)
        ok_btn.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(ok_btn)

        root = QVBoxLayout(self)
        root.addWidget(heading)
        root.addWidget(tips)
        root.addLayout(row)
