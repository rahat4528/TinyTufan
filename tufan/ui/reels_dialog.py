"""Daily Instagram Reels Counter dialog showing Total, PC (Chrome), Phone (manual), and 7-day chart."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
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
    RED,
    TEAL,
    danger_button_style,
    dialog_stylesheet,
    secondary_button_style,
)


class ReelsDialog(QDialog):
    """Displays daily Instagram Reels total, PC/Phone breakdown, connection state, and 7-day chart."""

    count_changed = Signal(int)
    pause_toggled = Signal(bool)

    def __init__(
        self,
        storage: Storage,
        daily_limit: int = 20,
        hotkey_hint: str = "",
        paused: bool = False,
        parent: QWidget | None = None,
        dark_mode: bool = False,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self._daily_limit = max(0, int(daily_limit))
        self._paused = bool(paused)
        self._dark_mode = dark_mode
        self.setWindowTitle("Daily Instagram Reels Counter")
        self.setMinimumWidth(450)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        font = choose_bilingual_font(10)
        self.setFont(font)

        self._conn_label = QLabel("", self)
        self._conn_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._count_label = QLabel("0", self)
        self._count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._count_label.setStyleSheet(f"font-size: 36px; font-weight: 700; color: {ORANGE};")

        self._breakdown_label = QLabel("", self)
        self._breakdown_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._breakdown_label.setWordWrap(True)

        self._subtitle = QLabel("", self)
        self._subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle.setWordWrap(True)

        self._inc_btn = QPushButton("+1 Phone Reel", self)
        self._inc_btn.clicked.connect(lambda: self._adjust(1))
        self._dec_btn = QPushButton("-1 Phone", self)
        self._dec_btn.setStyleSheet(secondary_button_style(dark_mode))
        self._dec_btn.clicked.connect(lambda: self._adjust(-1))
        self._pause_btn = QPushButton(self)
        self._pause_btn.setCheckable(True)
        self._pause_btn.setChecked(self._paused)
        self._pause_btn.setStyleSheet(secondary_button_style(dark_mode))
        self._pause_btn.toggled.connect(self._on_pause_toggled)
        self._reset_btn = QPushButton("Reset Today", self)
        self._reset_btn.setStyleSheet(danger_button_style())
        self._reset_btn.clicked.connect(self._on_reset)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self._inc_btn, 2)
        btn_row.addWidget(self._dec_btn, 1)
        btn_row.addWidget(self._pause_btn, 1)
        btn_row.addWidget(self._reset_btn, 1)

        self._chart = _BarChartWidget([], self, dark_mode=dark_mode, unit="", min_max=10)

        hint_text = (
            "PC Chrome: native messaging auto-registered (no ID paste, no open ports, no messages/passwords). "
            "Load unpacked from the extension folder in chrome://extensions/. Phone Reels are added manually."
        )
        if hotkey_hint:
            hint_text += f"\nQuick +1 Phone shortcut: {hotkey_hint}"
        hint = QLabel(hint_text, self)
        hint.setWordWrap(True)

        ext_btn = QPushButton("Open Chrome Extension Folder", self)
        ext_btn.setStyleSheet(secondary_button_style(dark_mode))
        ext_btn.clicked.connect(self._open_extension_folder)
        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet(secondary_button_style(dark_mode))
        close_btn.clicked.connect(self.close)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(ext_btn)
        bottom_row.addStretch()
        bottom_row.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self._conn_label)
        layout.addWidget(self._count_label)
        layout.addWidget(self._breakdown_label)
        layout.addWidget(self._subtitle)
        layout.addLayout(btn_row)
        layout.addWidget(self._chart)
        layout.addWidget(hint)
        layout.addLayout(bottom_row)

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(2000)
        self._refresh_timer.timeout.connect(self.refresh)
        self._refresh_timer.start()

        self._sync_pause_label()
        self.refresh()

    def _sync_pause_label(self) -> None:
        self._pause_btn.setText("Resume PC" if self._paused else "Pause PC")

    def _on_pause_toggled(self, checked: bool) -> None:
        self._paused = bool(checked)
        self._sync_pause_label()
        self.pause_toggled.emit(self._paused)
        self.refresh()

    def _open_extension_folder(self) -> None:
        if getattr(sys, "frozen", False):
            ext_dir = Path(sys.executable).resolve().parent / "extensions" / "tufan_reels_chrome"
        else:
            ext_dir = Path(__file__).resolve().parents[2] / "extensions" / "tufan_reels_chrome"
        if ext_dir.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(ext_dir)))

    def set_daily_limit(self, limit: int) -> None:
        self._daily_limit = max(0, int(limit))
        self.refresh()

    def _adjust(self, delta: int) -> None:
        new_count = self._storage.adjust_reels_count(delta, source="phone")
        self.refresh()
        self.count_changed.emit(new_count)

    def _on_reset(self) -> None:
        ans = QMessageBox.question(
            self,
            "Reset Today's Reels Count",
            "Reset today's PC and Phone Instagram Reels counts to 0?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        self._storage.reset_reels_count()
        self.refresh()
        self.count_changed.emit(0)

    def refresh(self) -> None:
        daily = self._storage.list_reels_daily_breakdown(days=7)
        today_total, today_pc, today_phone = daily[-1][1:] if daily else (0, 0, 0)
        week_total = sum(v[1] for v in daily)
        connected = self._storage.is_reels_extension_connected()

        if self._paused:
            self._conn_label.setText("PC Chrome auto-counting: Paused")
            self._conn_label.setStyleSheet(f"font-weight: 700; color: {ORANGE};")
        elif connected:
            self._conn_label.setText("PC Chrome extension: Connected (native messaging)")
            self._conn_label.setStyleSheet(f"font-weight: 700; color: {TEAL};")
        else:
            self._conn_label.setText("PC Chrome extension: Not connected")
            self._conn_label.setStyleSheet(f"font-weight: 700; color: {RED};")

        pc_text = str(today_pc) if (connected or today_pc > 0) else "Not connected"
        self._count_label.setText(str(today_total))
        self._breakdown_label.setText(f"PC (Chrome): {pc_text}   ·   Phone (manual): {today_phone}")
        if self._daily_limit > 0:
            self._subtitle.setText(
                f"Total today: {today_total} / {self._daily_limit} limit   ·   Last 7 days: {week_total}"
            )
        else:
            self._subtitle.setText(f"Total today: {today_total}   ·   Last 7 days: {week_total}")
        self._chart.set_data([(d, tot) for d, tot, _pc, _ph in daily])

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self._refresh_timer.stop()
        super().closeEvent(event)
