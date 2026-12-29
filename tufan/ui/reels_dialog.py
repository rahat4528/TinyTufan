"""Daily Instagram Reels Counter dialog with +/- controls, reset, and 7-day chart."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tufan.storage.database import Storage
from tufan.ui.speech_bubble import choose_bilingual_font
from tufan.ui.stats_dialog import _BarChartWidget
from tufan.ui.theme import (
    ORANGE,
    danger_button_style,
    dialog_stylesheet,
    secondary_button_style,
)


class ReelsDialog(QDialog):
    """Displays today's manual Instagram Reels count and 7-day history chart."""

    count_changed = Signal(int)

    def __init__(
        self,
        storage: Storage,
        daily_limit: int = 20,
        hotkey_hint: str = "",
        parent: QWidget | None = None,
        dark_mode: bool = False,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self._daily_limit = max(0, int(daily_limit))
        self.setWindowTitle("Daily Instagram Reels Counter")
        self.setMinimumWidth(420)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        font = choose_bilingual_font(10)
        self.setFont(font)

        self._count_label = QLabel("0", self)
        self._count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._count_label.setStyleSheet(f"font-size: 36px; font-weight: 700; color: {ORANGE};")

        self._subtitle = QLabel("", self)
        self._subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle.setWordWrap(True)

        self._inc_btn = QPushButton("+1 Reel Watched", self)
        self._inc_btn.clicked.connect(lambda: self._adjust(1))
        self._dec_btn = QPushButton("-1", self)
        self._dec_btn.setStyleSheet(secondary_button_style(dark_mode))
        self._dec_btn.clicked.connect(lambda: self._adjust(-1))
        self._reset_btn = QPushButton("Reset Today", self)
        self._reset_btn.setStyleSheet(danger_button_style())
        self._reset_btn.clicked.connect(self._on_reset)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self._inc_btn, 2)
        btn_row.addWidget(self._dec_btn, 1)
        btn_row.addWidget(self._reset_btn, 1)

        self._chart = _BarChartWidget([], self, dark_mode=dark_mode, unit="", min_max=10)

        hint_text = "Manual tracking only — no browser access, screenshots, or keylogging."
        if hotkey_hint:
            hint_text += f"\nQuick shortcut: {hotkey_hint}"
        hint = QLabel(hint_text, self)
        hint.setWordWrap(True)

        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet(secondary_button_style(dark_mode))
        close_btn.clicked.connect(self.close)

        layout = QVBoxLayout(self)
        layout.addWidget(self._count_label)
        layout.addWidget(self._subtitle)
        layout.addLayout(btn_row)
        layout.addWidget(self._chart)
        layout.addWidget(hint)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        self.refresh()

    def set_daily_limit(self, limit: int) -> None:
        self._daily_limit = max(0, int(limit))
        self.refresh()

    def _adjust(self, delta: int) -> None:
        new_count = self._storage.adjust_reels_count(delta)
        self.refresh()
        self.count_changed.emit(new_count)

    def _on_reset(self) -> None:
        ans = QMessageBox.question(
            self,
            "Reset Today's Reels Count",
            "Reset today's Instagram Reels counter to 0?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        self._storage.reset_reels_count()
        self.refresh()
        self.count_changed.emit(0)

    def refresh(self) -> None:
        daily = self._storage.list_reels_daily(days=7)
        today_count = daily[-1][1] if daily else 0
        week_total = sum(v for _, v in daily)
        self._count_label.setText(str(today_count))
        if self._daily_limit > 0:
            self._subtitle.setText(
                f"Today: {today_count} / {self._daily_limit} limit  ·  Last 7 days: {week_total}"
            )
        else:
            self._subtitle.setText(f"Today: {today_count}  ·  Last 7 days: {week_total}")
        self._chart.set_data(daily)
