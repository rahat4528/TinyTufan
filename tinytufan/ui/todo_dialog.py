"""Compact warm-styled To-Do List dialog with add, complete, delete, and nudge toggle."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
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

from tinytufan.storage.database import Storage
from tinytufan.ui.speech_bubble import choose_bilingual_font
from tinytufan.ui.theme import danger_button_style, dialog_stylesheet, secondary_button_style


class TodoDialog(QDialog):
    """Local SQLite-backed task list with gentle nudge toggle."""

    nudges_toggled = Signal(bool)

    def __init__(
        self,
        storage: Storage,
        nudges_enabled: bool = True,
        parent: QWidget | None = None,
        dark_mode: bool = False,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self.setWindowTitle("TinyTufan To-Do List")
        self.setMinimumWidth(360)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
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

        self._count_label = QLabel("", self)
        self._list = QListWidget(self)
        self._list.itemChanged.connect(self._on_item_changed)

        self._nudge_cb = QCheckBox("Gentle to-do nudges", self)
        self._nudge_cb.setChecked(nudges_enabled)
        self._nudge_cb.toggled.connect(self.nudges_toggled.emit)

        clear_done_btn = QPushButton("Clear Done", self)
        clear_done_btn.setStyleSheet(secondary_button_style(dark_mode))
        clear_done_btn.clicked.connect(self._on_clear_done)
        del_btn = QPushButton("Delete Selected", self)
        del_btn.setStyleSheet(danger_button_style())
        del_btn.clicked.connect(self._on_delete)
        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet(secondary_button_style(dark_mode))
        close_btn.clicked.connect(self.close)

        footer = QHBoxLayout()
        footer.addWidget(del_btn)
        footer.addWidget(clear_done_btn)
        footer.addStretch()
        footer.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self._count_label)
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
        tasks = self._storage.list_todos(include_completed=True)
        open_count = sum(1 for t in tasks if not t.completed)
        done_count = len(tasks) - open_count
        self._count_label.setText(
            f"{open_count} open  ·  {done_count} done" if tasks else "No tasks yet — add one above!"
        )
        for task in tasks:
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

    def _on_clear_done(self) -> None:
        for task in self._storage.list_todos(include_completed=True):
            if task.completed:
                self._storage.delete_todo(task.id)
        self.refresh()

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
