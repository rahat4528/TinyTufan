"""Warm-styled Startup Briefing dialog (Cortana-inspired local morning/login overview)."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tufan.features.startup_briefing import StartupBriefingData
from tufan.pet.dialogue import select_display_text
from tufan.ui.speech_bubble import choose_bilingual_font
from tufan.ui.theme import ORANGE, dialog_stylesheet, secondary_button_style


class StartupBriefingDialog(QDialog):
    """Compact local briefing card shown at startup when enabled in Settings."""

    start_focus_requested = Signal()
    open_todo_requested = Signal()

    def __init__(
        self,
        data: StartupBriefingData,
        language: str = "both",
        dark_mode: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Tufan Startup Briefing")
        self.setMinimumWidth(420)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        self.setFont(choose_bilingual_font(9))

        root = QVBoxLayout(self)
        root.setSpacing(10)

        greet_lbl = QLabel(select_display_text(data.greeting, language), self)
        greet_lbl.setWordWrap(True)
        greet_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {ORANGE};")
        root.addWidget(greet_lbl)

        sections: list[str] = []
        if data.reminders_today:
            lines = "\n".join(f"• {r.text} ({r.due_at.replace('T', ' ')})" for r in data.reminders_today[:5])
            sections.append(f"Today / Overdue Reminders:\n{lines}")
        else:
            sections.append("Today / Overdue Reminders: None due right now.")

        if data.open_todos:
            lines = "\n".join(f"• {t.text}" for t in data.open_todos[:5])
            sections.append(f"Open To-Do Tasks ({len(data.open_todos)}):\n{lines}")
        else:
            sections.append("Open To-Do Tasks: All clear!")

        if data.upcoming_deadlines:
            lines = "\n".join(f"• {dl.title} — {lbl}" for dl, lbl in data.upcoming_deadlines[:5])
            sections.append(f"Upcoming Deadlines:\n{lines}")

        sections.append(f"Today so far: {data.focus_minutes_today} min focused · {data.reels_today} Reel(s)")
        body = QLabel("\n\n".join(sections), self)
        body.setWordWrap(True)
        root.addWidget(body)

        if data.one_time:
            note = QLabel(
                "One-time startup briefing — automatically switched back to Off now.",
                self,
            )
            note.setWordWrap(True)
            bg = "#382F29" if dark_mode else "#FDF0DF"
            fg = "#FFE6C4" if dark_mode else "#6B442A"
            note.setStyleSheet(f"color: {fg}; background: {bg}; border-radius: 6px; padding: 6px;")
            root.addWidget(note)

        btns = QHBoxLayout()
        focus_btn = QPushButton("Start Focus Timer", self)
        focus_btn.clicked.connect(lambda: (self.start_focus_requested.emit(), self.accept()))
        todo_btn = QPushButton("Open To-Do", self)
        todo_btn.setStyleSheet(secondary_button_style(dark_mode))
        todo_btn.clicked.connect(lambda: (self.open_todo_requested.emit(), self.accept()))
        close_btn = QPushButton("Dismiss", self)
        close_btn.setStyleSheet(secondary_button_style(dark_mode))
        close_btn.clicked.connect(self.accept)
        btns.addWidget(focus_btn)
        btns.addWidget(todo_btn)
        btns.addStretch()
        btns.addWidget(close_btn)
        root.addLayout(btns)
