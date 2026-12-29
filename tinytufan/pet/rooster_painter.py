"""Original procedural painter for a realistic Bangladeshi Deshi rooster (দেশি মোরগ).

Key anatomical cues:
- Slim, upright posture (~45 cm tall to top of comb; strong scaly legs & small spur)
- Small head, 5-lobe serrated bright red comb, hanging red wattles
- Short curved horn-amber beak with articulated lower mandible synced to crowing
- Bright amber eye with crisp highlight and blinking
- Layered flowing golden-to-deep-red neck hackle feathers (soft strokes, not flat plastic)
- Reddish-brown layered wing coverts & dark glossy charcoal breast
- High, arched black sickle tail feathers with iridescent emerald-green sheen
"""

from __future__ import annotations

import math

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

from tinytufan.pet.moods import Mood
from tinytufan.pet.rooster_animation import RoosterFrame
from tinytufan.storage.database import default_data_dir

CANVAS_WIDTH = 93
CANVAS_HEIGHT = 124


def resolve_real_rooster_photo() -> Path | None:
    """Return a user-supplied real Deshi rooster transparent PNG if present."""
    candidates = [
        default_data_dir() / "rooster-photo.png",
        Path("assets") / "rooster-photo.png",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


class RoosterPainter:
    """Renders a Bangladeshi Deshi rooster (or user-supplied real PNG photo if present)."""

    def __init__(self, photo_path: Path | None = None) -> None:
        self._photo_path = photo_path if photo_path is not None else resolve_real_rooster_photo()
        self._photo: QPixmap | None = None
        if self._photo_path is not None and self._photo_path.is_file():
            pm = QPixmap(str(self._photo_path))
            if not pm.isNull():
                self._photo = pm

    def paint(
        self,
        painter: QPainter,
        rect: QRectF,
        frame: RoosterFrame,
    ) -> None:
        if self._photo is not None:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            bob = frame.breath * 1.4 + frame.head_bob_y * 0.35
            pad_bottom = rect.height() * (24.0 / 248.0)
            target = rect.adjusted(4.0, 4.0 + bob, -4.0, -pad_bottom + bob)
            scaled = self._photo.scaled(
                int(max(1, target.width())),
                int(max(1, target.height())),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            dx = target.left() + (target.width() - scaled.width()) * 0.5
            dy = target.bottom() - scaled.height()
            if frame.facing < 0:
                painter.translate(dx + scaled.width(), dy)
                painter.scale(-1.0, 1.0)
                painter.drawPixmap(0, 0, scaled)
            else:
                painter.drawPixmap(int(round(dx)), int(round(dy)), scaled)
            painter.restore()
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Normalize to logical 180 x 220 reference canvas sized cleanly to ~1.12x scale
        # with feet planted squarely above taskbar foot padding.
        sx = rect.width() / 172.0
        sy = rect.height() / 228.0
        scale = min(sx, sy) * 1.12
        pad_bottom = rect.height() * (26.0 / 248.0)
        tx = rect.left() + (rect.width() - 180.0 * scale) * 0.5
        ty = rect.top() + (rect.height() - pad_bottom) - 204.0 * scale
        painter.translate(tx, ty)
        painter.scale(scale, scale)

        cx = 92.0 + frame.body_offset_x
        ground_y = 204.0

        # Ground contact shadow (fades cleanly when held or airborne)
        air_fade = max(0.0, 1.0 - max(frame.held_amount, frame.fall_amount))
        if air_fade > 0.02:
            shadow_grad = QRadialGradient(cx, ground_y + 1.0, 40.0)
            shadow_grad.setColorAt(0.0, QColor(42, 26, 14, int(95 * air_fade)))
            shadow_grad.setColorAt(0.6, QColor(42, 26, 14, int(38 * air_fade)))
            shadow_grad.setColorAt(1.0, QColor(42, 26, 14, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(shadow_grad))
            painter.drawEllipse(QRectF(cx - 42.0, ground_y - 7.0, 84.0, 14.0))

        # Apply landing squash around feet + whole-body tumble/climb rotation around torso
        painter.translate(cx, ground_y)
        painter.scale(frame.squash_x, frame.squash_y)
        painter.translate(-cx, -ground_y)
        if abs(frame.rotation_deg) > 0.05:
            painter.translate(cx, ground_y - 68.0)
            painter.rotate(frame.rotation_deg)
            painter.translate(-cx, -(ground_y - 68.0))

        # Horizontal flip when facing left
        if frame.facing < 0:
            painter.translate(cx, 0.0)
            painter.scale(-1.0, 1.0)
            painter.translate(-cx, 0.0)

        hip_y = 148.0 + frame.body_offset_y + frame.breath * 0.4

        # 1. Back leg (slightly darker for 3D depth)
        self._draw_leg(
            painter,
            hip_x=cx - 9.0,
            hip_y=hip_y,
            ground_y=ground_y,
            lift=frame.leg_left_lift,
            swing=frame.leg_left_swing,
            back=True,
        )

        # Rotate upper torso gently around hip pivot
        painter.save()
        painter.translate(cx, hip_y)
        painter.rotate(frame.body_pitch)
        painter.translate(-cx, -hip_y)

        # 2. High arched glossy greenish-black sickle tail feathers
        self._draw_tail(painter, cx - 22.0, hip_y - 16.0, frame.tail_sway, frame.feather_ruffle)

        # 3. Upright slim torso + dark glossy charcoal breast
        self._draw_body(painter, cx, hip_y, frame.chest_puff, frame.breath, frame.feather_ruffle)

        # 4. Flowing golden-to-deep-red layered neck hackles + head
        self._draw_neck_and_head(painter, cx + 18.0, hip_y - 26.0, frame)

        # 5. Reddish-brown layered wing coverts (flaps smoothly during crow/alert)
        self._draw_wing(painter, cx - 6.0, hip_y - 12.0, frame.wing_flap, frame.feather_ruffle)

        painter.restore()

        # 6. Front leg with clear toes & small spur
        self._draw_leg(
            painter,
            hip_x=cx + 7.0,
            hip_y=hip_y + 1.0,
            ground_y=ground_y,
            lift=frame.leg_right_lift,
            swing=frame.leg_right_swing,
            back=False,
        )

        # 7. Mood and interaction visual cues (stars, hearts, grain, Zzz)
        self._draw_mood_accents(painter, cx, hip_y, ground_y, frame)

        painter.restore()

    def _draw_leg(
        self,
        painter: QPainter,
        hip_x: float,
        hip_y: float,
        ground_y: float,
        lift: float,
        swing: float,
        back: bool,
    ) -> None:
        drum_col = QColor("#2D2520") if back else QColor("#3E3028")
        shank_light = QColor("#B9904E") if back else QColor("#DEB468")
        shank_dark = QColor("#7E5B28") if back else QColor("#9E7434")
        outline = QColor(42, 26, 16, 190)

        foot_x = hip_x + swing * 18.0
        foot_y = ground_y - lift * 16.0
        knee_x = hip_x + swing * 6.0 - 4.0
        knee_y = (hip_y + foot_y) * 0.5 - 3.0

        # Feathered drumstick / thigh
        thigh = QPainterPath()
        thigh.moveTo(hip_x - 8.0, hip_y - 8.0)
        thigh.quadTo(hip_x + 9.0, hip_y - 4.0, knee_x + 5.0, knee_y + 3.0)
        thigh.lineTo(knee_x - 5.0, knee_y + 3.0)
        thigh.closeSubpath()
        painter.setPen(QPen(outline, 1.0))
        painter.setBrush(drum_col)
        painter.drawPath(thigh)

        # Slim scaly shank
        painter.setPen(QPen(shank_dark, 5.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(knee_x, knee_y), QPointF(foot_x, foot_y - 2.0))
        painter.setPen(QPen(shank_light, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(knee_x - 0.5, knee_y), QPointF(foot_x - 0.5, foot_y - 2.0))

        # Subtle scale notches on shank
        painter.setPen(QPen(QColor(84, 56, 22, 130), 0.9))
        for k in range(1, 5):
            f = k / 5.0
            sx = knee_x + (foot_x - knee_x) * f
            sy = knee_y + (foot_y - knee_y) * f
            painter.drawLine(QPointF(sx - 2.0, sy), QPointF(sx + 2.0, sy))

        # Small rear spur (classic adult Deshi rooster trait)
        spur_x = knee_x + (foot_x - knee_x) * 0.62
        spur_y = knee_y + (foot_y - knee_y) * 0.62
        spur = QPainterPath()
        spur.moveTo(spur_x - 1.5, spur_y - 1.5)
        spur.lineTo(spur_x - 8.5, spur_y + 1.5)
        spur.lineTo(spur_x - 1.5, spur_y + 2.2)
        spur.closeSubpath()
        painter.setPen(QPen(outline, 0.8))
        painter.setBrush(QColor("#EED9B5"))
        painter.drawPath(spur)

        # Clear toes (3 forward + 1 rear hallux) with tiny claws
        painter.setPen(QPen(shank_dark, 2.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        toe_offsets = [(12.5, 0.5), (10.0, 3.2), (6.5, -1.6), (-8.5, 1.2)]
        for dx, dy in toe_offsets:
            painter.drawLine(QPointF(foot_x, foot_y - 1.5), QPointF(foot_x + dx, foot_y + dy))
        painter.setPen(QPen(QColor("#F3E5CE"), 1.0))
        for dx, dy in toe_offsets:
            painter.drawLine(
                QPointF(foot_x + dx, foot_y + dy),
                QPointF(foot_x + dx + (2.0 if dx > 0 else -1.8), foot_y + dy + 0.8),
            )

    def _draw_tail(
        self,
        painter: QPainter,
        root_x: float,
        root_y: float,
        sway_deg: float,
        ruffle: float,
    ) -> None:
        painter.save()
        painter.translate(root_x, root_y)
        painter.rotate(sway_deg + ruffle * 3.0)

        # Layered high arched sickle feathers with glossy emerald-green sheen
        # Kept safely inside logical canvas (x >= 4) so PetWindow never clips tail tips.
        plumes = [
            # (ctrl1_x, ctrl1_y, ctrl2_x, ctrl2_y, tip_x, tip_y, width, highlight)
            (-12, -62, -46, -84, -56, -28, 12.5, "#1E6F5C"),
            (-18, -54, -56, -72, -62, -14, 11.5, "#14594B"),
            (-10, -46, -44, -60, -52, -4, 10.5, "#24826B"),
            (-6, -34, -34, -44, -42, 10, 9.5, "#1A5E50"),
            (-3, -24, -26, -28, -32, 18, 8.5, "#103D34"),
        ]
        for c1x, c1y, c2x, c2y, tx, ty, w, sheen in plumes:
            path = QPainterPath()
            path.moveTo(4, 4)
            path.cubicTo(c1x, c1y, c2x, c2y, tx, ty)
            path.cubicTo(c2x + w * 0.48, c2y + w, c1x + w * 0.58, c1y + w, -3, 12)
            path.closeSubpath()

            grad = QLinearGradient(0, 0, tx, ty)
            grad.setColorAt(0.0, QColor("#151A19"))
            grad.setColorAt(0.45, QColor(sheen))
            grad.setColorAt(0.75, QColor("#0F2420"))
            grad.setColorAt(1.0, QColor("#0B0F0E"))

            painter.setPen(QPen(QColor(8, 12, 11, 210), 0.9))
            painter.setBrush(QBrush(grad))
            painter.drawPath(path)

            # Glossy green highlight strictly INSIDE the feather plume
            hi = QPainterPath()
            hi.moveTo(0.0, 6.0)
            hi.cubicTo(
                c1x + w * 0.25,
                c1y + w * 0.42,
                c2x + w * 0.22,
                c2y + w * 0.42,
                (tx + c2x + w * 0.24) * 0.5,
                (ty + c2y + w * 0.42) * 0.5,
            )
            painter.setPen(QPen(QColor(115, 224, 184, 72), 1.25))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(hi)

        # Curved golden-bronze saddle feathers draping softly over the tail base
        saddle_plumes = [
            (6, -6, -8, -4, -18, 12),
            (4, -2, -12, 4, -24, 19),
            (0, 2, -16, 10, -28, 25),
            (-3, 6, -16, 16, -24, 30),
        ]
        for sx, sy, mx, my, ex, ey in saddle_plumes:
            sf = QPainterPath()
            sf.moveTo(sx, sy)
            sf.quadTo(mx, my - 3.0, ex, ey)
            sf.quadTo(mx + 4.5, my + 5.5, sx + 2.0, sy + 7.5)
            sf.closeSubpath()
            sgrad = QLinearGradient(sx, sy, ex, ey)
            sgrad.setColorAt(0.0, QColor("#A93215"))
            sgrad.setColorAt(0.55, QColor("#E28A2E"))
            sgrad.setColorAt(1.0, QColor("#C64B1F"))
            painter.setPen(QPen(QColor(68, 22, 10, 145), 0.7))
            painter.setBrush(QBrush(sgrad))
            painter.drawPath(sf)

        painter.restore()

    def _draw_body(
        self,
        painter: QPainter,
        cx: float,
        hip_y: float,
        chest_puff: float,
        breath: float,
        ruffle: float,
    ) -> None:
        puff = chest_puff * 7.5 + breath * 0.7 + ruffle * 2.0
        body = QPainterPath()
        body.moveTo(cx - 28.0, hip_y - 16.0)
        body.cubicTo(cx - 10.0, hip_y - 36.0, cx + 18.0 + puff * 0.3, hip_y - 42.0, cx + 32.0 + puff, hip_y - 16.0)
        body.cubicTo(cx + 38.0 + puff, hip_y + 4.0, cx + 18.0, hip_y + 16.0, cx - 4.0, hip_y + 14.0)
        body.cubicTo(cx - 24.0, hip_y + 12.0, cx - 34.0, hip_y - 2.0, cx - 28.0, hip_y - 16.0)
        body.closeSubpath()

        # Dark glossy charcoal-black breast with warm bronze shoulder transition
        grad = QLinearGradient(cx - 24, hip_y - 38, cx + 32, hip_y + 14)
        grad.setColorAt(0.0, QColor("#6E2414"))
        grad.setColorAt(0.32, QColor("#2B1F1B"))
        grad.setColorAt(0.68, QColor("#181C1B"))
        grad.setColorAt(1.0, QColor("#0F1312"))
        painter.setPen(QPen(QColor(22, 16, 12, 200), 1.3))
        painter.setBrush(QBrush(grad))
        painter.drawPath(body)

        # Layered soft breast feather scallops (avoid plastic flat look)
        painter.setPen(QPen(QColor(68, 92, 82, 95), 1.1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for row in range(3):
            for col in range(3):
                fx = cx + 4.0 + col * 9.0 + (row % 2) * 4.0 + puff * 0.55
                fy = hip_y - 16.0 + row * 9.0
                arc = QPainterPath()
                arc.moveTo(fx - 4.0, fy - 3.0)
                arc.quadTo(fx + 2.0, fy + 4.0, fx - 2.0, fy + 7.0)
                painter.drawPath(arc)

    def _draw_wing(
        self,
        painter: QPainter,
        anchor_x: float,
        anchor_y: float,
        wing_flap: float,
        ruffle: float,
    ) -> None:
        painter.save()
        painter.translate(anchor_x, anchor_y)
        painter.rotate(-wing_flap * 42.0 - ruffle * 4.0)

        wing = QPainterPath()
        wing.moveTo(16.0, -10.0)
        wing.cubicTo(4.0, -16.0, -20.0, -6.0, -26.0, 12.0)
        wing.cubicTo(-10.0, 16.0, 12.0, 12.0, 20.0, -2.0)
        wing.closeSubpath()

        grad = QLinearGradient(16, -12, -24, 14)
        grad.setColorAt(0.0, QColor("#A93C1B"))
        grad.setColorAt(0.55, QColor("#7E2813"))
        grad.setColorAt(1.0, QColor("#251D1A"))
        painter.setPen(QPen(QColor(46, 18, 10, 195), 1.1))
        painter.setBrush(QBrush(grad))
        painter.drawPath(wing)

        # Layered wing covert & primary feather tips
        for k in range(5):
            fx = -2.0 - k * 4.6
            fy = -2.0 + k * 2.5
            painter.setPen(QPen(QColor("#D16E2D") if k < 3 else QColor("#1F473D"), 1.3))
            painter.drawArc(QRectF(fx - 7.0, fy - 4.0, 14.0, 9.0), 200 * 16, 150 * 16)
        painter.restore()

    def _draw_neck_and_head(
        self,
        painter: QPainter,
        base_x: float,
        base_y: float,
        frame: RoosterFrame,
    ) -> None:
        stretch_y = frame.neck_stretch * 17.0
        stretch_x = frame.neck_stretch * 7.0
        head_x = base_x + 12.0 + stretch_x + frame.head_turn * 3.5
        head_y = base_y - 38.0 - stretch_y + frame.head_bob_y

        # Flowing golden-to-deep-red neck cape / hackle base with scalloped feather edge
        neck = QPainterPath()
        neck.moveTo(base_x - 17.0, base_y + 10.0)
        neck.cubicTo(base_x - 18.0, base_y - 20.0, head_x - 15.0, head_y + 6.0, head_x - 8.0, head_y - 8.0)
        neck.lineTo(head_x + 8.0, head_y - 6.0)
        neck.cubicTo(head_x + 12.0, head_y + 10.0, base_x + 20.0, base_y - 8.0, base_x + 18.0, base_y + 12.0)
        # Soft teardrop-pointed cape bottom instead of a straight flat line
        for k in range(5, -1, -1):
            frac = k / 5.0
            tip_x = base_x - 15.0 + frac * 31.0
            tip_y = base_y + 19.0 + (1.0 - abs(frac - 0.5) * 2.0) * 5.0
            mid_x = tip_x - 3.0
            neck.quadTo(tip_x + 2.0, tip_y + 1.0, tip_x, tip_y)
            neck.quadTo(mid_x - 1.0, tip_y - 7.0, mid_x - 2.0, base_y + 10.0)
        neck.closeSubpath()

        ngrad = QLinearGradient(head_x, head_y - 8.0, base_x - 4.0, base_y + 22.0)
        ngrad.setColorAt(0.0, QColor("#A92A17"))
        ngrad.setColorAt(0.35, QColor("#DC6621"))
        ngrad.setColorAt(0.75, QColor("#F0A93E"))
        ngrad.setColorAt(1.0, QColor("#B94418"))
        painter.setPen(QPen(QColor(78, 26, 12, 155), 0.9))
        painter.setBrush(QBrush(ngrad))
        painter.drawPath(neck)

        # Individual layered soft hackle feather blades cascading naturally
        for k in range(7):
            frac = k / 6.0
            sx = head_x - 6.5 + frac * 13.0
            sy = head_y + 4.0
            ex = base_x - 14.0 + frac * 29.0 + math.sin(frame.feather_ruffle * 6.0 + k) * 2.0
            ey = base_y + 17.5 + (1.0 - abs(frac - 0.5) * 2.0) * 5.5
            blade = QPainterPath()
            blade.moveTo(sx, sy)
            blade.quadTo((sx + ex) * 0.5 - 2.2, (sy + ey) * 0.5, ex, ey)
            blade.quadTo((sx + ex) * 0.5 + 2.2, (sy + ey) * 0.5, sx, sy)
            col = QColor("#F4B84E") if k % 2 == 0 else QColor("#C63B19")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(col)
            painter.drawPath(blade)

        # Small head silhouette
        painter.save()
        painter.translate(head_x, head_y)
        painter.rotate(-frame.neck_stretch * 14.0 + frame.head_turn * 6.0)

        # 5-lobe serrated bright red comb
        comb = QPainterPath()
        comb.moveTo(-11.0, -7.0)
        for lx, ly in [(-12, -20), (-6, -15), (-2, -24), (3, -16), (8, -22), (10, -13), (12, -17), (12, -6)]:
            comb.lineTo(lx, ly)
        comb.closeSubpath()
        cgrad = QLinearGradient(0, -24, 0, -5)
        cgrad.setColorAt(0.0, QColor("#EA352D"))
        cgrad.setColorAt(1.0, QColor("#9E1614"))
        painter.setPen(QPen(QColor("#6E1110"), 1.0))
        painter.setBrush(QBrush(cgrad))
        painter.drawPath(comb)

        # Hanging bright red wattles under beak
        wattle = QPainterPath()
        wattle.moveTo(6.0, 4.0)
        wattle.cubicTo(13.0, 6.0, 14.0, 19.0, 7.0, 20.0)
        wattle.cubicTo(1.0, 20.0, 2.0, 8.0, 6.0, 4.0)
        wattle.closeSubpath()
        painter.drawPath(wattle)

        # Red face & small white/amber ear lobe
        painter.setPen(QPen(QColor("#6B2214"), 1.0))
        painter.setBrush(QColor("#C83024"))
        painter.drawEllipse(QRectF(-10.0, -9.0, 21.0, 17.0))
        painter.setBrush(QColor("#F3DEC2"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(-8.5, -1.0, 5.2, 4.0))

        # Articulated short curved horn-amber beak (opens wide for crowing!)
        open_deg = frame.beak_open * 34.0
        # Upper mandible
        upper = QPainterPath()
        upper.moveTo(9.0, -4.5)
        upper.quadTo(19.0, -4.0, 22.0, 1.5)
        upper.lineTo(9.0, 1.0)
        upper.closeSubpath()
        painter.setPen(QPen(QColor("#6D4A22"), 0.9))
        painter.setBrush(QColor("#E6BA6A"))
        painter.drawPath(upper)

        # Lower mandible (rotates open based on frame.beak_open)
        painter.save()
        painter.translate(9.0, 1.0)
        painter.rotate(open_deg)
        lower = QPainterPath()
        lower.moveTo(0.0, 0.0)
        lower.lineTo(11.5, 0.5)
        lower.quadTo(6.0, 4.0, 0.0, 3.0)
        lower.closeSubpath()
        painter.setBrush(QColor("#C99848"))
        painter.drawPath(lower)
        painter.restore()

        # Bright amber eye with blink / sleepy lid / upset brow
        if frame.blink > 0.65:
            painter.setPen(QPen(QColor("#3E1A14"), 1.6))
            painter.drawLine(QPointF(0.0, -3.0), QPointF(6.5, -3.0))
        else:
            painter.setPen(QPen(QColor("#3A1A12"), 0.8))
            painter.setBrush(QColor("#F2A824"))
            painter.drawEllipse(QRectF(0.0, -5.8, 6.4, 6.2))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#1A130F"))
            if frame.dizzy_amount > 0.25:
                off = math.sin(frame.dizzy_phase) * 1.1
                painter.drawEllipse(QRectF(2.1 + off, -4.2, 2.4, 2.4))
            else:
                painter.drawEllipse(QRectF(2.1, -4.2, 2.8, 3.0))
                painter.setBrush(QColor("#FFFFFF"))
                painter.drawEllipse(QRectF(3.3, -4.6, 1.3, 1.3))
            if frame.mood == Mood.SLEEPY or frame.blink > 0.35:
                painter.setPen(QPen(QColor("#5C1C14"), 1.3))
                painter.drawLine(QPointF(-0.4, -3.6), QPointF(6.6, -3.1))

        if frame.mood == Mood.UPSET:
            painter.setPen(QPen(QColor("#4A100C"), 1.7))
            painter.drawLine(QPointF(-0.5, -7.2), QPointF(6.5, -5.0))

        painter.restore()

    def _draw_mood_accents(
        self,
        painter: QPainter,
        cx: float,
        hip_y: float,
        ground_y: float,
        frame: RoosterFrame,
    ) -> None:
        # Spinning dizzy stars above head
        if frame.dizzy_amount > 0.08:
            painter.save()
            painter.setOpacity(min(1.0, frame.dizzy_amount))
            for k in range(3):
                ang = frame.dizzy_phase + k * (2.0 * math.pi / 3.0)
                sx = cx + 28.0 + math.cos(ang) * 16.0
                sy = hip_y - 96.0 + math.sin(ang) * 5.0
                painter.setPen(QPen(QColor("#B8472E"), 0.8))
                painter.setBrush(QColor("#FFD05B"))
                painter.drawEllipse(QRectF(sx - 3.0, sy - 3.0, 6.0, 6.0))
            painter.restore()

        # Cheerful floating coral hearts while being petted
        if frame.pet_amount > 0.05:
            painter.save()
            painter.setOpacity(min(1.0, frame.pet_amount))
            for k in range(2):
                prog = (frame.mood_phase * 0.45 + k * 0.45) % 1.0
                hx = cx + 10.0 + k * 14.0
                hy = hip_y - 68.0 - prog * 26.0
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#E85D4A"))
                painter.drawEllipse(QRectF(hx - 4.0, hy - 3.0, 4.5, 4.5))
                painter.drawEllipse(QRectF(hx - 0.5, hy - 3.0, 4.5, 4.5))
                tri = QPainterPath()
                tri.moveTo(hx - 4.0, hy)
                tri.lineTo(hx + 4.0, hy)
                tri.lineTo(hx, hy + 5.2)
                tri.closeSubpath()
                painter.drawPath(tri)
            painter.restore()

        # Golden grain seeds on ground during feeding
        if frame.feed_amount > 0.05:
            painter.save()
            painter.setOpacity(min(1.0, frame.feed_amount))
            painter.setPen(QPen(QColor("#8C5A14"), 0.7))
            painter.setBrush(QColor("#F4C44E"))
            for gx, gy in ((cx + 42.0, ground_y - 2.0), (cx + 49.0, ground_y - 0.5), (cx + 55.0, ground_y - 2.5)):
                painter.drawEllipse(QRectF(gx, gy, 4.2, 2.8))
            painter.restore()

        # Subtle floating Z for sleepy mood
        if frame.mood == Mood.SLEEPY:
            painter.save()
            drift = (frame.mood_phase * 0.3) % 1.0
            painter.setOpacity(max(0.2, 1.0 - drift))
            painter.setPen(QPen(QColor("#1F7A70"), 1.6))
            zx = cx + 38.0 + drift * 8.0
            zy = hip_y - 82.0 - drift * 14.0
            painter.drawLine(QPointF(zx, zy), QPointF(zx + 6.0, zy))
            painter.drawLine(QPointF(zx + 6.0, zy), QPointF(zx, zy + 7.0))
            painter.drawLine(QPointF(zx, zy + 7.0), QPointF(zx + 6.0, zy + 7.0))
            painter.restore()
