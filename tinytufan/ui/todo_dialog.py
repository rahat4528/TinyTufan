"""Compact warm-styled To-Do List dialog with add, complete, delete, and nudge toggle."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tinytufan.storage.database import Storage
from tinytufan.ui.speech_bubble import choose_bilingual_font


class TodoDialog(QDialog):
    """Local SQLite-backed task list with gentle nudge toggle."""

    nudges_toggled = Signal(bool)

    def __init__(
        self,
        storage: Storage,
        nudges_enabled: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self.setWindowTitle("TinyTufan To-Do List")
        self.setMinimumWidth(360)
        self.setStyleSheet(
            "QDialog { background: #FFF8EE; color: #3B2416; }"
            "QLineEdit, QListWidget { background: #FFFFFF; border: 1.3px solid #D7A06A; border-radius: 6px; padding: 4px; }"
            "QPushButton { background: #E58A3E; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 12px; font-weight: 600; }"
            "QPushButton:hover { background: #D2762B; }"
        )
        font = choose_bilingual_font(10)
        self.setFont(font)

        self._input = QLineEdit(self)
        self._input.setPlaceholderText("New task...")
        self._input.returnPressed.connect(self._on_add)
        add_btn = QPushButton("Add", self)
        add_btn.clicked.connect(self._on_add)

        top = QHBoxLayout()
        top.addWidget(self._input)
        top.addWidget(add_btn)

        self._list = QListWidget(self)
        self._list.itemChanged.connect(self._on_item_changed)

        self._nudge_cb = QCheckBox("Gentle to-do nudges", self)
        self._nudge_cb.setChecked(nudges_enabled)
        self._nudge_cb.toggled.connect(self.nudges_toggled.emit)

        del_btn = QPushButton("Delete Selected", self)
        del_btn.setStyleSheet("background: #C96A4B; color: #FFFFFF;")
        del_btn.clicked.connect(self._on_delete)
        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet("background: #C9B29B; color: #3B2416;")
        close_btn.clicked.connect(self.close)

        footer = QHBoxLayout()
        footer.addWidget(del_btn)
        footer.addStretch()
        footer.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self._list)
        layout.addWidget(self._nudge_cb)
        layout.addLayout(footer)

        self._refreshing = False
        self.refresh()

    @property
    def list_widget(self) -> QListWidget:
        return self._list

    def refresh(self) -> None:
        self._refreshing = True
        self._list.clear()
        for task in self._storage.list_todos(include_completed=True):
            item = QListWidgetItem(task.text)
            item.setData(Qt.ItemDataRole.UserRole, task.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if task.completed else Qt.CheckState.Unchecked
            )
            if task.completed:
                f = item.font()
                f.setStrikeOut(True)
                item.setFont(f)
            self._list.addItem(item)
        self._refreshing = False

    def _on_add(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._storage.add_todo(text)
        self._input.clear()
        self.refresh()

    def _on_item_changed(self, item: QListWidgetItem) -> None:
        if self._refreshing:
            return
        tid = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(tid, int):
            completed = item.checkState() == Qt.CheckState.Checked
            self._storage.set_todo_completed(tid, completed)
            self.refresh()

    def _on_delete(self) -> None:
        item = self._list.currentItem()
        if item is None:
            return
        tid = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(tid, int):
            self._storage.delete_todo(tid)
            self.refresh()
