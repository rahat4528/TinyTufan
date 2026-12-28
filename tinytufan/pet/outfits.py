"""Original procedural outfits (hats, glasses, scarf, bowtie) for TinyTufan."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

OUTFITS: dict[str, str] = {
    "none": "None",
    "party_hat": "Party Hat",
    "wizard_hat": "Wizard Hat",
    "sunglasses": "Sunglasses",
    "bowtie": "Red Bowtie",
    "scarf": "Winter Scarf",
}

DEFAULT_OUTFIT_ID = "none"


def draw_outfit(
    painter: QPainter,
    outfit_id: str,
    cx: float,
    head_y: float,
    collar_y: float,
) -> None:
    """Render an optional original accessory over Tufan's head or collar."""
    oid = outfit_id.strip().lower()
    if oid == "none" or oid not in OUTFITS:
        return

    painter.save()
    if oid == "party_hat":
        cone = QPainterPath()
        cone.moveTo(cx - 19.0, head_y - 36.0)
        cone.lineTo(cx + 2.0, head_y - 76.0)
        cone.lineTo(cx + 19.0, head_y - 36.0)
        cone.closeSubpath()
        grad = QLinearGradient(cx - 18, head_y - 76, cx + 18, head_y - 36)
        grad.setColorAt(0.0, QColor("#1F7A70"))
        grad.setColorAt(0.55, QColor("#F59A3C"))
        grad.setColorAt(1.0, QColor("#B8472E"))
        painter.setPen(QPen(QColor("#3A2A20"), 1.6))
        painter.setBrush(QBrush(grad))
        painter.drawPath(cone)
        # Pom-pom
        painter.setBrush(QColor("#FFE6C4"))
        painter.drawEllipse(QRectF(cx - 4.0, head_y - 82.0, 12.0, 12.0))

    elif oid == "wizard_hat":
        brim = QRectF(cx - 38.0, head_y - 44.0, 76.0, 14.0)
        cone = QPainterPath()
        cone.moveTo(cx - 22.0, head_y - 40.0)
        cone.quadTo(cx - 8.0, head_y - 78.0, cx + 14.0, head_y - 82.0)
        cone.lineTo(cx + 22.0, head_y - 40.0)
        cone.closeSubpath()
        grad = QLinearGradient(cx - 22, head_y - 82, cx + 22, head_y - 38)
        grad.setColorAt(0.0, QColor("#243B55"))
        grad.setColorAt(1.0, QColor("#141E30"))
        painter.setPen(QPen(QColor("#111722"), 1.6))
        painter.setBrush(QBrush(grad))
        painter.drawPath(cone)
        painter.drawEllipse(brim)
        # Tiny gold star
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFE066"))
        star = QPainterPath()
        for k in range(8):
            a = k * (math.pi / 4.0) - math.pi * 0.5
            r = 6.0 if k % 2 == 0 else 2.5
            pt = QPointF(cx + math.cos(a) * r, head_y - 54.0 + math.sin(a) * r)
            star.moveTo(pt) if k == 0 else star.lineTo(pt)
        star.closeSubpath()
        painter.drawPath(star)

    elif oid == "sunglasses":
        painter.setPen(QPen(QColor("#1F1A17"), 2.2))
        painter.setBrush(QColor(28, 34, 42, 220))
        painter.drawRoundedRect(QRectF(cx - 35.0, head_y - 12.0, 28.0, 19.0), 6.0, 6.0)
        painter.drawRoundedRect(QRectF(cx + 7.0, head_y - 12.0, 28.0, 19.0), 6.0, 6.0)
        painter.drawLine(QPointF(cx - 7.0, head_y - 4.0), QPointF(cx + 7.0, head_y - 4.0))
        # Subtle lens glint
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 85))
        painter.drawRect(QRectF(cx - 30.0, head_y - 9.0, 5.0, 11.0))
        painter.drawRect(QRectF(cx + 12.0, head_y - 9.0, 5.0, 11.0))

    elif oid == "bowtie":
        painter.setPen(QPen(QColor("#6E2416"), 1.3))
        painter.setBrush(QColor("#B8472E"))
        left = QPainterPath()
        left.moveTo(cx, collar_y + 2.0)
        left.lineTo(cx - 17.0, collar_y - 7.0)
        left.lineTo(cx - 17.0, collar_y + 11.0)
        left.closeSubpath()
        right = QPainterPath()
        right.moveTo(cx, collar_y + 2.0)
        right.lineTo(cx + 17.0, collar_y - 7.0)
        right.lineTo(cx + 17.0, collar_y + 11.0)
        right.closeSubpath()
        painter.drawPath(left)
        painter.drawPath(right)
        painter.drawEllipse(QRectF(cx - 4.5, collar_y - 2.5, 9.0, 9.0))

    elif oid == "scarf":
        painter.setPen(QPen(QColor("#144D47"), 1.4))
        painter.setBrush(QColor("#1F7A70"))
        painter.drawRoundedRect(QRectF(cx - 31.0, collar_y - 6.0, 62.0, 14.0), 6.0, 6.0)
        # Hanging scarf tail
        tail = QRectF(cx + 10.0, collar_y + 4.0, 14.0, 26.0)
        painter.drawRoundedRect(tail, 5.0, 5.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFE6C4"))
        painter.drawRect(QRectF(cx + 11.0, collar_y + 22.0, 12.0, 3.0))

    painter.restore()
