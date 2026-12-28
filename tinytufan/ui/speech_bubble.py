"""Rounded, warm-styled, screen-clamped speech bubble with readable Bangla font support."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


def choose_bilingual_font(point_size: int = 10) -> QFont:
    """Pick a clean font available on Windows with crisp Bangla shaping."""
    families = set(QFontDatabase.families())
    for preferred in ("Nirmala UI", "Vrinda", "Noto Sans Bengali", "Segoe UI"):
        if preferred in families:
            font = QFont(preferred, point_size)
            font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
            return font
    font = QFont()
    font.setPointSize(point_size)
    return font


class SpeechBubble(QWidget):
    """Floating rounded bubble anchored near Tufan that never clips off screen."""

    def __init__(self, parent: QWidget | None = None, font_size: int = 10) -> None:
        super().__init__(parent)
        self.setWindowTitle("TinyTufan Speech")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._font_size = max(8, min(18, int(font_size)))
        self._label = QLabel(self)
        self._label.setTextFormat(Qt.TextFormat.PlainText)
        self._label.setWordWrap(True)
        self._label.setFont(choose_bilingual_font(self._font_size))
        self._label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._label.setMaximumWidth(250)
        self._label.setStyleSheet("color: #3B2416; background: transparent; padding: 2px;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.addWidget(self._label)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    @property
    def text(self) -> str:
        return self._label.text()

    @property
    def font_size(self) -> int:
        return self._font_size

    def set_font_size(self, point_size: int) -> None:
        self._font_size = max(8, min(18, int(point_size)))
        self._label.setFont(choose_bilingual_font(self._font_size))
        self.adjustSize()

    def show_message(
        self,
        text: str,
        anchor_rect: QRect,
        duration_ms: int = 5500,
    ) -> None:
        """Display ``text`` next to ``anchor_rect`` clamped inside the active monitor."""
        clean = text.strip()
        if not clean:
            return
        max_chars = 360
        if len(clean) > max_chars:
            clean = clean[: max_chars - 1].rstrip() + "…"
        self._label.setText(clean)

        screen = QGuiApplication.screenAt(anchor_rect.center()) or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
        else:
            avail = QRect(0, 0, 1920, 1040)

        max_w = max(180, min(320, avail.width() - 48))
        self._label.setMaximumWidth(max_w)
        self._label.setMaximumHeight(max(100, avail.height() - 64))
        self.adjustSize()

        # Prefer above Tufan; flip below if near the top edge.
        x = anchor_rect.center().x() - self.width() // 2
        y = anchor_rect.top() - self.height() + 6
        if y < avail.top() + 8:
            y = anchor_rect.bottom() - 8

        x = max(avail.left() + 8, min(avail.right() - self.width() - 8, x))
        y = max(avail.top() + 8, min(avail.bottom() - self.height() - 8, y))

        self.move(QPoint(x, y))
        self.show()
        self.raise_()

        if duration_ms > 0:
            self._hide_timer.start(duration_ms)
        else:
            self._hide_timer.stop()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt override)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(3, 3, -3, -3)

        # Soft drop shadow
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(rect.translated(0, 2), 14, 14)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(58, 34, 18, 42))
        painter.drawPath(shadow_path)

        # Warm cream bubble body with gentle caramel border
        body_path = QPainterPath()
        body_path.addRoundedRect(rect, 14, 14)
        painter.setBrush(QColor("#FFF8EE"))
        painter.setPen(QPen(QColor("#D7A06A"), 1.8))
        painter.drawPath(body_path)
        painter.end()
