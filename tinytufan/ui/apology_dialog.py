"""Small apology input dialog accepting 'sorry' or 'দুঃখিত'."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tinytufan.pet.dialogue import is_apology_text
from tinytufan.ui.speech_bubble import choose_bilingual_font
from tinytufan.ui.theme import RED, dialog_stylesheet, secondary_button_style


class ApologyDialog(QDialog):
    """Prompts the user to apologize to Tufan by typing 'sorry' or 'দুঃখিত'."""

    def __init__(self, parent: QWidget | None = None, dark_mode: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle("Apologize to Tufan")
        self.setFixedWidth(300)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        font = choose_bilingual_font(10)

        prompt = QLabel('Type "sorry" or "দুঃখিত" to apologize:', self)
        prompt.setFont(font)
        prompt.setWordWrap(True)

        self._input = QLineEdit(self)
        self._input.setFont(font)
        self._input.setPlaceholderText("sorry / দুঃখিত")

        self._hint = QLabel("", self)
        self._hint.setFont(font)
        self._hint.setStyleSheet(f"color: {RED};")

        submit = QPushButton("Send", self)
        submit.clicked.connect(self._on_submit)
        cancel = QPushButton("Cancel", self)
        cancel.setStyleSheet(secondary_button_style(dark_mode))
        cancel.clicked.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(cancel)
        btn_row.addWidget(submit)

        layout = QVBoxLayout(self)
        layout.addWidget(prompt)
        layout.addWidget(self._input)
        layout.addWidget(self._hint)
        layout.addLayout(btn_row)

        self._input.returnPressed.connect(self._on_submit)

    @property
    def input_edit(self) -> QLineEdit:
        return self._input

    def _on_submit(self) -> None:
        if is_apology_text(self._input.text()):
            self.accept()
        else:
            self._hint.setText('Tufan is waiting for "sorry" or "দুঃখিত".')
