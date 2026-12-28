"""Exam and deadline countdown dialog for TinyTufan."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tinytufan.features.deadlines import format_countdown_label
from tinytufan.storage.database import Storage
from tinytufan.ui.speech_bubble import choose_bilingual_font
from tinytufan.ui.theme import danger_button_style, dialog_stylesheet, secondary_button_style


class DeadlinesDialog(QDialog):
    """Manage exams and deadlines with automatic 7, 3, 1, and 0-day nudges."""

    def __init__(
        self,
        storage: Storage,
        parent: QWidget | None = None,
        dark_mode: bool = False,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self.setWindowTitle("Exams & Deadlines")
        self.setMinimumSize(400, 340)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        self.setFont(choose_bilingual_font(9))

        self._hint = QLabel("Tufan nudges you 7, 3, and 1 days before — and on the day.", self)
        self._hint.setWordWrap(True)

        self._title_input = QLineEdit(self)
        self._title_input.setPlaceholderText("Exam or deadline title...")
        self._title_input.returnPressed.connect(self._on_add)

        self._date_input = QDateEdit(self)
        self._date_input.setCalendarPopup(True)
        default_d = date.today() + timedelta(days=7)
        self._date_input.setDate(QDate(default_d.year, default_d.month, default_d.day))

        add_btn = QPushButton("Add", self)
        add_btn.clicked.connect(self._on_add)

        add_row = QHBoxLayout()
        add_row.addWidget(self._title_input, 1)
        add_row.addWidget(self._date_input)
        add_row.addWidget(add_btn)

        self._list = QListWidget(self)

        done_btn = QPushButton("Toggle Done", self)
        done_btn.setStyleSheet(secondary_button_style(dark_mode))
        done_btn.clicked.connect(self._on_toggle_done)

        del_btn = QPushButton("Delete", self)
        del_btn.setStyleSheet(danger_button_style())
        del_btn.clicked.connect(self._on_delete)

        btn_row = QHBoxLayout()
        btn_row.addWidget(done_btn)
        btn_row.addStretch()
        btn_row.addWidget(del_btn)

        root = QVBoxLayout(self)
        root.addWidget(self._hint)
        root.addLayout(add_row)
        root.addWidget(self._list, 1)
        root.addLayout(btn_row)

        self.refresh()

    def refresh(self) -> None:
        self._list.clear()
        today = date.today()
        items = self._storage.list_deadlines(include_completed=True)
        if not items:
            empty = QListWidgetItem("No deadlines yet. Add an exam or project above!")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self._list.addItem(empty)
            return
        for d in items:
            prefix = "✓ " if d.completed else "• "
            tag = "Done" if d.completed else format_countdown_label(d.due_date, today)
            item = QListWidgetItem(f"{prefix}{d.title} — {d.due_date} ({tag})")
            item.setData(Qt.ItemDataRole.UserRole, (d.id, d.completed))
            self._list.addItem(item)

    def _selected(self) -> tuple[int, bool] | None:
        item = self._list.currentItem()
        if item is None:
            return None
        val = item.data(Qt.ItemDataRole.UserRole)
        return val if isinstance(val, tuple) and len(val) == 2 else None

    def _on_add(self) -> None:
        title = self._title_input.text().strip()
        if not title:
            return
        qd = self._date_input.date()
        iso = f"{qd.year():04d}-{qd.month():02d}-{qd.day():02d}"
        self._storage.add_deadline(title, iso)
        self._title_input.clear()
        self.refresh()

    def _on_toggle_done(self) -> None:
        sel = self._selected()
        if sel is None:
            return
        did, done = sel
        self._storage.set_deadline_completed(did, not done)
        self.refresh()

    def _on_delete(self) -> None:
        sel = self._selected()
        if sel is None:
            return
        self._storage.delete_deadline(sel[0])
        self.refresh()
