"""Daily and weekly Focus Statistics dialog with lightweight QPainter bar charts."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tufan.storage.database import Storage
from tufan.ui.speech_bubble import choose_bilingual_font
from tufan.ui.theme import (
    CARD_DARK,
    CARD_LIGHT,
    CREAM,
    INK,
    ORANGE,
    dialog_stylesheet,
    secondary_button_style,
)


class _BarChartWidget(QWidget):
    """Lightweight warm-styled bar chart rendered purely with QPainter (light & dark mode)."""

    def __init__(
        self,
        data: list[tuple[str, int]],
        parent: QWidget | None = None,
        dark_mode: bool = False,
        unit: str = "m",
        min_max: int = 30,
    ) -> None:
        super().__init__(parent)
        self._data = data
        self._dark_mode = dark_mode
        self._unit = unit
        self._min_max = max(1, int(min_max))
        self.setMinimumSize(360, 180)

    def set_data(self, data: list[tuple[str, int]]) -> None:
        self._data = data
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        bg = QColor(CARD_DARK if self._dark_mode else CARD_LIGHT)
        fg = QColor(CREAM if self._dark_mode else INK)
        p.fillRect(QRectF(0, 0, w, h), bg)

        pad_l, pad_r, pad_t, pad_b = 18.0, 18.0, 22.0, 32.0
        chart_w = max(10.0, w - pad_l - pad_r)
        chart_h = max(10.0, h - pad_t - pad_b)

        # Baseline
        p.setPen(QPen(QColor(ORANGE), 1.2))
        p.drawLine(int(pad_l), int(pad_t + chart_h), int(pad_l + chart_w), int(pad_t + chart_h))

        if not self._data:
            p.end()
            return

        max_val = max(self._min_max, max(v for _, v in self._data))
        slot = chart_w / len(self._data)
        bar_w = max(14.0, slot * 0.56)

        for idx, (day_iso, mins) in enumerate(self._data):
            x = pad_l + idx * slot + (slot - bar_w) * 0.5
            bar_h = (mins / max_val) * (chart_h - 6.0)
            y = pad_t + chart_h - bar_h

            if bar_h > 1.0:
                grad = QLinearGradient(x, y, x, pad_t + chart_h)
                grad.setColorAt(0.0, QColor(ORANGE))
                grad.setColorAt(1.0, QColor("#C66A2B"))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(grad)
                p.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 5.0, 5.0)

            p.setPen(fg)
            if mins > 0:
                p.drawText(QRectF(x - 6, y - 18, bar_w + 12, 16), Qt.AlignmentFlag.AlignCenter, f"{mins}{self._unit}")
            label = day_iso[5:]  # MM-DD
            p.drawText(QRectF(x - 10, pad_t + chart_h + 6, bar_w + 20, 18), Qt.AlignmentFlag.AlignCenter, label)

        p.end()


class StatsDialog(QDialog):
    """Displays daily and 7-day weekly focus session totals and bar chart."""

    def __init__(self, storage: Storage, parent: QWidget | None = None, dark_mode: bool = False) -> None:
        super().__init__(parent)
        self._storage = storage
        self.setWindowTitle("Focus Statistics")
        self.setMinimumWidth(420)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        font = choose_bilingual_font(10)
        self.setFont(font)

        self._summary = QLabel("", self)
        self._summary.setFont(font)
        self._chart = _BarChartWidget([], self, dark_mode=dark_mode)

        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet(secondary_button_style(dark_mode))
        close_btn.clicked.connect(self.close)

        layout = QVBoxLayout(self)
        layout.addWidget(self._summary)
        layout.addWidget(self._chart)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        self.refresh()

    def refresh(self) -> None:
        daily = self._storage.focus_minutes_by_day(days=7)
        today_mins = daily[-1][1] if daily else 0
        week_mins = sum(m for _, m in daily)
        sessions = len(self._storage.list_focus_sessions())
        self._summary.setText(
            f"Today: {today_mins} min   |   Last 7 days: {week_mins} min   |   Total sessions: {sessions}"
        )
        self._chart.set_data(daily)
