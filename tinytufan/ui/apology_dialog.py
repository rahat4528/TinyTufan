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


class ApologyDialog(QDialog):
    """Prompts the user to apologize to Tufan by typing 'sorry' or 'দুঃখিত'."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Apologize to Tufan")
        self.setFixedWidth(300)
        self.setStyleSheet(
            "QDialog { background: #FFF8EE; color: #3B2416; }"
            "QLineEdit { background: #FFFFFF; border: 1.5px solid #D7A06A; border-radius: 8px; padding: 6px; }"
            "QPushButton { background: #E58A3E; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; }"
            "QPushButton:hover { background: #D2762B; }"
        )
        font = choose_bilingual_font(10)

        prompt = QLabel('Type "sorry" or "দুঃখিত" to apologize:', self)
        prompt.setFont(font)
        prompt.setWordWrap(True)

        self._input = QLineEdit(self)
        self._input.setFont(font)
        self._input.setPlaceholderText("sorry / দুঃখিত")

        self._hint = QLabel("", self)
        self._hint.setFont(font)
        self._hint.setStyleSheet("color: #A63A22;")

        submit = QPushButton("Send", self)
        submit.clicked.connect(self._on_submit)
        cancel = QPushButton("Cancel", self)
        cancel.setStyleSheet("background: #C9B29B; color: #3B2416;")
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
