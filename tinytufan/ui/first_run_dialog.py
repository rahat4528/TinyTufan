"""Short first-run quick-start guide for TinyTufan."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from tinytufan.ui.speech_bubble import choose_bilingual_font
from tinytufan.ui.theme import dialog_stylesheet


class FirstRunDialog(QDialog):
    """Concise welcome card covering dragging, menu, apologizing, language, and API keys."""

    def __init__(self, parent: QWidget | None = None, dark_mode: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle("Welcome to TinyTufan!")
        self.setMinimumWidth(420)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        self.setFont(choose_bilingual_font(9))

        heading = QLabel("Hi! I'm Tufan — here's a quick 20-second guide:", self)
        heading.setStyleSheet("font-weight: bold; font-size: 13px;")

        tips = QLabel(
            "• <b>Drag & perch:</b> Drag me anywhere on your screen to perch. "
            "If I get lost, right-click the tray icon → <b>Bring Tufan back</b>.<br><br>"
            "• <b>Right-click menu:</b> Organized into <b>Play</b>, <b>Productivity</b>, "
            "and <b>Settings</b> — with <b>Mute</b>, <b>Hide</b>, and <b>Quit</b> right at top level.<br><br>"
            "• <b>Apologizing:</b> Double-clicking while I'm perched makes me tumble and get upset. "
            "Choose <b>Say sorry</b> or type <b>sorry</b> / <b>দুঃখিত</b> to cheer me up.<br><br>"
            "• <b>Language:</b> Switch between English, Bangla, or both under "
            "<b>Settings → Language</b> (shortcut: <b>Ctrl+Alt+T</b> hides/calls me).<br><br>"
            "• <b>Optional API keys:</b> Bangla online voice (Azure Speech) and AI Chat/Push-to-Talk "
            "(Gemini) are optional. Enter your own keys in <b>Settings</b> — they are encrypted locally "
            "with Windows DPAPI and never shared or bundled.",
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
