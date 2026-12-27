"""Compact Snooze dialog for active reminders (5 / 10 / 30 min or Done)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tinytufan.ui.speech_bubble import choose_bilingual_font


class SnoozeDialog(QDialog):
    """Lets the user complete a fired reminder or snooze it for 5, 10, or 30 minutes."""

    snoozed = Signal(int)   # minutes
    completed = Signal()

    def __init__(self, reminder_text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Reminder")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedWidth(340)
        self._acted = False
        self.setStyleSheet(
            "QDialog { background: #FFF8EE; color: #3B2416; }"
            "QPushButton { background: #E58A3E; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 10px; font-weight: 600; }"
            "QPushButton:hover { background: #D2762B; }"
        )
        font = choose_bilingual_font(10)

        label = QLabel(f"Reminder:\n{reminder_text}", self)
        label.setFont(font)
        label.setWordWrap(True)

        row = QHBoxLayout()
        for mins in (5, 10, 30):
            btn = QPushButton(f"Snooze {mins}m", self)
            btn.clicked.connect(lambda _=False, m=mins: self._snooze(m))
            row.addWidget(btn)

        done_btn = QPushButton("Done", self)
        done_btn.setStyleSheet("background: #3B8C75; color: #FFFFFF;")
        done_btn.clicked.connect(self._done)

        layout = QVBoxLayout(self)
        layout.addWidget(label)
        layout.addLayout(row)
        layout.addWidget(done_btn)

    def _snooze(self, minutes: int) -> None:
        self._acted = True
        self.snoozed.emit(minutes)
        self.accept()

    def _done(self) -> None:
        self._acted = True
        self.completed.emit()
        self.accept()

    @property
    def acted(self) -> bool:
        return self._acted

    def show_on_top(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
