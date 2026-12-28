"""Soft 3D-styled renderer for Tufan, drawn from separate layered parts."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

from tinytufan.pet.animation import AnimationFrame
from tinytufan.pet.moods import Mood
from tinytufan.pet.outfits import DEFAULT_OUTFIT_ID, draw_outfit
from tinytufan.pet.skins import DEFAULT_SKIN_ID, SkinPalette, get_skin

# Logical canvas coordinates (centered horizontally around x=110)
CANVAS_WIDTH = 220
CANVAS_HEIGHT = 260

# Warm ginger-tabby palette (soft 3D look with warm cream accents)
_FUR_LIGHT = QColor("#F8B675")
_FUR_MID = QColor("#E58A3E")
_FUR_DEEP = QColor("#B95B22")
_FUR_SHADOW = QColor("#8D3D15")
_STRIPE = QColor("#9C481B")

_CREAM_LIGHT = QColor("#FFF7EC")
_CREAM_MID = QColor("#F3DEC3")
_CREAM_SHADOW = QColor("#D8B894")

_EAR_INNER_TOP = QColor("#F4B2A0")
_EAR_INNER_BOTTOM = QColor("#D97A6C")

_COLLAR_LIGHT = QColor("#355F7D")
_COLLAR_DARK = QColor("#1C3446")
_GOLD_LIGHT = QColor("#FFE38E")
_GOLD_MID = QColor("#DFAA3B")
_GOLD_DARK = QColor("#9E6A14")

_IRIS_TOP = QColor("#3B9E92")
_IRIS_BOTTOM = QColor("#194F4B")
_PUPIL = QColor("#161A20")
_NOSE_TOP = QColor("#D97E6E")
_NOSE_BOTTOM = QColor("#9E4E42")
_OUTLINE = QColor(94, 46, 20, 145)


class CatPainter:
    """Draws Tufan using separate shaded parts with soft gradients and shadows."""

    def paint(
        self,
        painter: QPainter,
        rect: QRectF,
        frame: AnimationFrame,
        mood: Mood = Mood.CONTENT,
        skin_id: str = DEFAULT_SKIN_ID,
        outfit_id: str = DEFAULT_OUTFIT_ID,
    ) -> None:
        skin = get_skin(skin_id)
        self._apply_skin(skin)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        scale_x = rect.width() / CANVAS_WIDTH
        scale_y = rect.height() / CANVAS_HEIGHT
        scale = min(scale_x, scale_y)
        offset_x = rect.x() + (rect.width() - CANVAS_WIDTH * scale) * 0.5
        offset_y = rect.y() + (rect.height() - CANVAS_HEIGHT * scale) * 0.5
        painter.translate(offset_x, offset_y)
        painter.scale(scale, scale)

        cx = CANVAS_WIDTH * 0.5  # 110.0
        breath = frame.breath_offset

        # 1. Soft contact shadow beneath perch / legs (fades while airborne/held)
        shadow_alpha = max(0.0, 1.0 - 0.72 * frame.fall_amount - 0.58 * frame.held_amount)
        self._draw_shadow(painter, cx, 198.0, breath, shadow_alpha)

        # Apply whole-body tumble/tilt rotation and bounce squash/stretch around body pivot
        painter.save()
        pivot_y = 206.0
        if abs(frame.rotation_deg) > 0.01:
            painter.translate(cx, 134.0)
            painter.rotate(frame.rotation_deg)
            painter.translate(-cx, -134.0)
        painter.translate(cx, pivot_y)
        painter.scale(frame.squash_x, frame.squash_y)
        painter.translate(-cx, -pivot_y)

        # 2. Animated tail behind the body
        self._draw_tail(painter, cx + 24.0, 166.0 + breath * 0.6, frame)

        # 3. Dangling back legs (stretch slightly lower when held)
        leg_drop = frame.held_amount * 7.0 + frame.fall_amount * 3.0
        self._draw_dangling_leg(
            painter, cx - 22.0, 178.0 + breath * 0.35 + leg_drop, frame.leg_swing_left, is_left=True
        )
        self._draw_dangling_leg(
            painter, cx + 22.0, 178.0 + breath * 0.35 + leg_drop, frame.leg_swing_right, is_left=False
        )

        # 4. Soft torso with breathing scale and warm chest bib
        self._draw_body(painter, cx, 152.0 + breath, frame)

        # 5. Masculine signature collar + brass tag
        self._draw_collar(painter, cx, 128.0 + breath * 0.9)

        # 6. Front paws (droop slightly when held, reach slightly when falling)
        paw_y = 179.0 + breath * 0.45 + frame.held_amount * 6.0 - frame.fall_amount * 5.0
        paw_tilt = 4.0 + frame.held_amount * 14.0 - frame.fall_amount * 18.0
        self._draw_front_paw(painter, cx - 24.0, paw_y, tilt=-paw_tilt)
        self._draw_front_paw(painter, cx + 24.0, paw_y, tilt=paw_tilt)

        # 7. Head + ears + face (subtle bob following breathing)
        head_y = 88.0 + breath * 1.15 - frame.held_amount * 3.0
        self._draw_head_group(painter, cx, head_y, frame, mood)

        # 7b. Optional procedural outfit accessory
        draw_outfit(painter, outfit_id, cx, head_y, 128.0 + breath * 0.9)

        # 8. Mood & interaction accents (dizzy stars, sleepy Zzz, upset puff, treat, hearts)
        if frame.dizzy_amount > 0.02 or mood == Mood.DIZZY:
            self._draw_dizzy_stars(painter, cx, head_y - 54.0, frame.dizzy_phase, max(frame.dizzy_amount, 1.0 if mood == Mood.DIZZY else 0.0))
        elif mood == Mood.SLEEPY:
            self._draw_sleepy_zzz(painter, cx + 44.0, head_y - 44.0, frame.mood_phase)
        elif mood == Mood.UPSET:
            self._draw_upset_puff(painter, cx + 48.0, head_y - 36.0, frame.mood_phase)
        if frame.pet_amount > 0.02:
            self._draw_pet_hearts(painter, cx, head_y - 46.0, frame.mood_phase, frame.pet_amount)
        if frame.feed_amount > 0.02:
            self._draw_fish_treat(painter, cx, head_y + 28.0, frame.mood_phase, frame.feed_amount)

        painter.restore()
        painter.restore()

    def _draw_shadow(
        self, painter: QPainter, cx: float, y: float, breath: float, alpha_scale: float = 1.0
    ) -> None:
        if alpha_scale <= 0.02:
            return
        rx = 50.0 - breath * 0.8
        ry = 11.0
        grad = QRadialGradient(cx, y, rx)
        grad.setColorAt(0.0, QColor(32, 22, 16, int(78 * alpha_scale)))
        grad.setColorAt(0.6, QColor(32, 22, 16, int(30 * alpha_scale)))
        grad.setColorAt(1.0, QColor(32, 22, 16, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QRectF(cx - rx, y - ry, rx * 2.0, ry * 2.0))

    def _draw_tail(
        self, painter: QPainter, anchor_x: float, anchor_y: float, frame: AnimationFrame
    ) -> None:
        rad1 = math.radians(frame.tail_angle)
        rad2 = math.radians(frame.tail_angle + frame.tail_tip_curl)

        p0 = QPointF(anchor_x, anchor_y)
        p1 = QPointF(anchor_x + 28.0 + math.sin(rad1) * 14.0, anchor_y - 14.0 - math.cos(rad1) * 8.0)
        p2 = QPointF(anchor_x + 44.0 + math.sin(rad2) * 18.0, anchor_y - 54.0 + math.cos(rad2) * 6.0)
        p3 = QPointF(anchor_x + 36.0 + math.sin(rad2) * 26.0, anchor_y - 82.0 + abs(math.sin(rad2)) * 10.0)

        path = QPainterPath(p0)
        path.cubicTo(p1, p2, p3)

        painter.save()
        painter.translate(2.0, 4.0)
        shadow_pen = QPen(QColor(35, 18, 8, 42), 18.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(shadow_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.restore()

        outline_pen = QPen(_OUTLINE, 18.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(outline_pen)
        painter.drawPath(path)

        grad = QLinearGradient(p0, p3)
        grad.setColorAt(0.0, _FUR_DEEP)
        grad.setColorAt(0.42, _FUR_MID)
        grad.setColorAt(0.75, _FUR_LIGHT)
        grad.setColorAt(1.0, _CREAM_LIGHT)
        tail_pen = QPen(QBrush(grad), 15.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(tail_pen)
        painter.drawPath(path)

        stripe_pen = QPen(QColor(145, 65, 22, 115), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(stripe_pen)
        for t in (0.30, 0.52, 0.72):
            pt = path.pointAtPercent(t)
            ang = path.angleAtPercent(t)
            painter.save()
            painter.translate(pt)
            painter.rotate(-ang)
            painter.drawLine(QPointF(0.0, -5.2), QPointF(0.0, 5.2))
            painter.restore()

    def _draw_dangling_leg(
        self,
        painter: QPainter,
        hip_x: float,
        hip_y: float,
        swing_angle: float,
        is_left: bool,
    ) -> None:
        painter.save()
        painter.translate(hip_x, hip_y)
        painter.rotate(swing_angle)

        leg_rect = QRectF(-11.0, -2.0, 22.0, 42.0)
        grad = QLinearGradient(-11.0, 0.0, 11.0, 0.0)
        if is_left:
            grad.setColorAt(0.0, _FUR_LIGHT)
            grad.setColorAt(0.55, _FUR_MID)
            grad.setColorAt(1.0, _FUR_DEEP)
        else:
            grad.setColorAt(0.0, _FUR_MID)
            grad.setColorAt(0.45, _FUR_LIGHT)
            grad.setColorAt(1.0, _FUR_DEEP)

        painter.setPen(QPen(_OUTLINE, 1.6))
        painter.setBrush(QBrush(grad))
        painter.drawRoundedRect(leg_rect, 11.0, 11.0)

        paw_rect = QRectF(-12.0, 28.0, 24.0, 17.0)
        paw_grad = QRadialGradient(-3.0, 32.0, 16.0)
        paw_grad.setColorAt(0.0, _CREAM_LIGHT)
        paw_grad.setColorAt(0.7, _CREAM_MID)
        paw_grad.setColorAt(1.0, _CREAM_SHADOW)
        painter.setBrush(QBrush(paw_grad))
        painter.drawEllipse(paw_rect)

        painter.setPen(QPen(QColor(156, 116, 82, 140), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(-4.0, 37.5), QPointF(-4.0, 42.5))
        painter.drawLine(QPointF(4.0, 37.5), QPointF(4.0, 42.5))
        painter.restore()

    def _draw_body(
        self, painter: QPainter, cx: float, cy: float, frame: AnimationFrame
    ) -> None:
        painter.save()
        painter.translate(cx, cy)
        painter.scale(frame.breath_scale_x, frame.breath_scale_y)

        body_path = QPainterPath()
        body_path.moveTo(0.0, -34.0)
        body_path.cubicTo(30.0, -34.0, 46.0, -8.0, 44.0, 18.0)
        body_path.cubicTo(42.0, 38.0, 22.0, 43.0, 0.0, 43.0)
        body_path.cubicTo(-22.0, 43.0, -42.0, 38.0, -44.0, 18.0)
        body_path.cubicTo(-46.0, -8.0, -30.0, -34.0, 0.0, -34.0)

        body_grad = QRadialGradient(-15.0, -14.0, 62.0)
        body_grad.setColorAt(0.0, _FUR_LIGHT)
        body_grad.setColorAt(0.58, _FUR_MID)
        body_grad.setColorAt(0.92, _FUR_DEEP)
        body_grad.setColorAt(1.0, _FUR_SHADOW)

        painter.setPen(QPen(_OUTLINE, 1.8))
        painter.setBrush(QBrush(body_grad))
        painter.drawPath(body_path)

        painter.save()
        painter.setClipPath(body_path)
        stripe_pen = QPen(QColor(150, 68, 24, 105), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(stripe_pen)
        painter.drawArc(QRectF(-56.0, -8.0, 30.0, 16.0), -30 * 16, 80 * 16)
        painter.drawArc(QRectF(-58.0, 8.0, 34.0, 18.0), -25 * 16, 75 * 16)
        painter.drawArc(QRectF(26.0, -8.0, 30.0, 16.0), 130 * 16, 80 * 16)
        painter.drawArc(QRectF(24.0, 8.0, 34.0, 18.0), 130 * 16, 75 * 16)
        painter.restore()

        bib_grad = QRadialGradient(-5.0, -2.0, 34.0)
        bib_grad.setColorAt(0.0, _CREAM_LIGHT)
        bib_grad.setColorAt(0.75, _CREAM_MID)
        bib_grad.setColorAt(1.0, _CREAM_SHADOW)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bib_grad))
        painter.drawEllipse(QRectF(-23.0, -20.0, 46.0, 50.0))

        hl_grad = QRadialGradient(-18.0, -14.0, 20.0)
        hl_grad.setColorAt(0.0, QColor(255, 244, 224, 72))
        hl_grad.setColorAt(1.0, QColor(255, 244, 224, 0))
        painter.setBrush(QBrush(hl_grad))
        painter.drawEllipse(QRectF(-38.0, -30.0, 38.0, 32.0))
        painter.restore()

    def _draw_collar(self, painter: QPainter, cx: float, y: float) -> None:
        painter.save()
        collar_rect = QRectF(cx - 29.0, y - 5.0, 58.0, 13.0)
        collar_grad = QLinearGradient(collar_rect.left(), collar_rect.top(), collar_rect.left(), collar_rect.bottom())
        collar_grad.setColorAt(0.0, _COLLAR_LIGHT)
        collar_grad.setColorAt(1.0, _COLLAR_DARK)

        painter.setPen(QPen(QColor(20, 34, 46, 175), 1.4))
        painter.setBrush(QBrush(collar_grad))
        painter.drawRoundedRect(collar_rect, 6.5, 6.5)

        tag_rect = QRectF(cx - 7.5, y + 4.5, 15.0, 15.0)
        tag_grad = QRadialGradient(cx - 2.5, y + 9.0, 9.5)
        tag_grad.setColorAt(0.0, _GOLD_LIGHT)
        tag_grad.setColorAt(0.65, _GOLD_MID)
        tag_grad.setColorAt(1.0, _GOLD_DARK)
        painter.setPen(QPen(QColor(115, 76, 16, 190), 1.3))
        painter.setBrush(QBrush(tag_grad))
        painter.drawEllipse(tag_rect)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 240, 180))
        painter.drawEllipse(QRectF(cx - 3.8, y + 7.5, 3.8, 3.2))
        painter.restore()

    def _draw_front_paw(self, painter: QPainter, x: float, y: float, tilt: float) -> None:
        painter.save()
        painter.translate(x, y)
        painter.rotate(tilt)

        paw_rect = QRectF(-13.5, -9.0, 27.0, 21.0)
        paw_grad = QRadialGradient(-3.5, -4.0, 18.0)
        paw_grad.setColorAt(0.0, _CREAM_LIGHT)
        paw_grad.setColorAt(0.7, _CREAM_MID)
        paw_grad.setColorAt(1.0, _CREAM_SHADOW)
        painter.setPen(QPen(_OUTLINE, 1.5))
        painter.setBrush(QBrush(paw_grad))
        painter.drawEllipse(paw_rect)

        painter.setPen(QPen(QColor(156, 116, 82, 150), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(-4.5, 2.0), QPointF(-4.5, 9.5))
        painter.drawLine(QPointF(4.5, 2.0), QPointF(4.5, 9.5))
        painter.restore()

    def _draw_head_group(
        self,
        painter: QPainter,
        cx: float,
        cy: float,
        frame: AnimationFrame,
        mood: Mood,
    ) -> None:
        ear_perk = -frame.held_amount * 7.0 + frame.fall_amount * 6.0
        self._draw_ear(painter, cx - 34.0, cy - 30.0, is_left=True, twitch=frame.ear_twitch_left + ear_perk)
        self._draw_ear(painter, cx + 34.0, cy - 30.0, is_left=False, twitch=frame.ear_twitch_right - ear_perk)
        self._draw_cheek_tufts(painter, cx, cy + 4.0)

        head_rect = QRectF(cx - 50.0, cy - 44.0, 100.0, 86.0)
        head_grad = QRadialGradient(cx - 16.0, cy - 22.0, 68.0)
        head_grad.setColorAt(0.0, _FUR_LIGHT)
        head_grad.setColorAt(0.56, _FUR_MID)
        head_grad.setColorAt(0.92, _FUR_DEEP)
        head_grad.setColorAt(1.0, _FUR_SHADOW)

        painter.setPen(QPen(_OUTLINE, 1.8))
        painter.setBrush(QBrush(head_grad))
        painter.drawEllipse(head_rect)

        self._draw_forehead_stripes(painter, cx, cy - 28.0)

        muzzle_grad = QRadialGradient(cx - 4.0, cy + 12.0, 28.0)
        muzzle_grad.setColorAt(0.0, _CREAM_LIGHT)
        muzzle_grad.setColorAt(0.78, _CREAM_MID)
        muzzle_grad.setColorAt(1.0, _CREAM_SHADOW)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(muzzle_grad))
        painter.drawEllipse(QRectF(cx - 24.0, cy + 3.0, 48.0, 32.0))

        self._draw_eye(painter, cx - 21.0, cy - 3.0, frame, mood, is_left=True)
        self._draw_eye(painter, cx + 21.0, cy - 3.0, frame, mood, is_left=False)
        if mood == Mood.FOCUSED:
            self._draw_focused_glasses(painter, cx, cy - 3.0)
        if mood in (Mood.HAPPY, Mood.EXCITED):
            self._draw_cheek_blush(painter, cx, cy + 12.0)
        self._draw_nose_and_mouth(painter, cx, cy + 11.0, frame, mood)
        self._draw_whiskers(painter, cx, cy + 13.0)

        hl_grad = QRadialGradient(cx - 22.0, cy - 26.0, 24.0)
        hl_grad.setColorAt(0.0, QColor(255, 248, 232, 85))
        hl_grad.setColorAt(1.0, QColor(255, 248, 232, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(hl_grad))
        painter.drawEllipse(QRectF(cx - 42.0, cy - 42.0, 40.0, 28.0))

    def _draw_ear(
        self, painter: QPainter, x: float, y: float, is_left: bool, twitch: float
    ) -> None:
        painter.save()
        painter.translate(x, y)
        base_tilt = -20.0 if is_left else 20.0
        painter.rotate(base_tilt + twitch)

        outer = QPainterPath()
        outer.moveTo(-18.0, 16.0)
        outer.quadTo(-15.0, -18.0, 0.0, -24.0)
        outer.quadTo(15.0, -18.0, 18.0, 16.0)
        outer.closeSubpath()

        outer_grad = QLinearGradient(-12.0, -22.0, 12.0, 16.0)
        outer_grad.setColorAt(0.0, _FUR_LIGHT)
        outer_grad.setColorAt(0.6, _FUR_MID)
        outer_grad.setColorAt(1.0, _FUR_DEEP)

        painter.setPen(QPen(_OUTLINE, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QBrush(outer_grad))
        painter.drawPath(outer)

        inner = QPainterPath()
        inner.moveTo(-9.5, 11.0)
        inner.quadTo(-7.5, -9.0, 0.0, -14.5)
        inner.quadTo(7.5, -9.0, 9.5, 11.0)
        inner.closeSubpath()

        inner_grad = QLinearGradient(0.0, -14.0, 0.0, 11.0)
        inner_grad.setColorAt(0.0, _EAR_INNER_BOTTOM)
        inner_grad.setColorAt(1.0, _EAR_INNER_TOP)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(inner_grad))
        painter.drawPath(inner)
        painter.restore()

    def _draw_forehead_stripes(self, painter: QPainter, cx: float, y: float) -> None:
        painter.save()
        pen = QPen(QColor(_STRIPE.red(), _STRIPE.green(), _STRIPE.blue(), 150), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(cx, y - 9.0), QPointF(cx, y + 3.0))
        painter.drawLine(QPointF(cx - 10.5, y - 6.0), QPointF(cx - 7.5, y + 4.0))
        painter.drawLine(QPointF(cx + 10.5, y - 6.0), QPointF(cx + 7.5, y + 4.0))
        painter.restore()

    def _draw_cheek_tufts(self, painter: QPainter, cx: float, y: float) -> None:
        painter.save()
        painter.setPen(QPen(_OUTLINE, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(_FUR_MID)
        for sign in (-1.0, 1.0):
            tuft = QPainterPath()
            tuft.moveTo(cx + sign * 44.0, y - 3.0)
            tuft.quadTo(cx + sign * 56.0, y + 2.0, cx + sign * 46.0, y + 8.0)
            tuft.quadTo(cx + sign * 54.0, y + 13.0, cx + sign * 42.0, y + 16.0)
            painter.drawPath(tuft)
        painter.restore()

    def _draw_eye(
        self,
        painter: QPainter,
        x: float,
        y: float,
        frame: AnimationFrame,
        mood: Mood,
        is_left: bool,
    ) -> None:
        painter.save()

        # Dizzy spiral eyes when recovering from a hard landing/tumble
        if frame.dizzy_amount > 0.45 or mood == Mood.DIZZY:
            painter.setPen(QPen(QColor(58, 34, 18, 220), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(QColor("#FFF9F2"))
            painter.drawEllipse(QRectF(x - 10.0, y - 10.0, 20.0, 20.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            spiral = QPainterPath()
            direction = 1.0 if is_left else -1.0
            for step in range(28):
                a = step * 0.45 * direction + frame.dizzy_phase * direction
                r = 0.28 * step
                pt = QPointF(x + math.cos(a) * r, y + math.sin(a) * r)
                if step == 0:
                    spiral.moveTo(pt)
                else:
                    spiral.lineTo(pt)
            painter.drawPath(spiral)
            painter.restore()
            return

        # Joyful curved eyes for HAPPY
        if mood == Mood.HAPPY and frame.blink_amount < 0.85:
            painter.setPen(QPen(QColor(58, 30, 14, 225), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(x - 10.5, y - 6.0, 21.0, 16.0), 15 * 16, 150 * 16)
            painter.restore()
            return

        eye_w = 21.0 + frame.held_amount * 1.6 + frame.fall_amount * 1.4
        eye_h = 22.0 + frame.held_amount * 1.8 + frame.fall_amount * 1.6
        open_ratio = max(0.08, 1.0 - frame.blink_amount)

        if frame.blink_amount >= 0.85:
            painter.setPen(QPen(QColor(64, 34, 18, 220), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            arc_rect = QRectF(x - eye_w * 0.48, y - 3.0, eye_w * 0.96, 10.0)
            start = 195 * 16 if mood == Mood.SLEEPY else 15 * 16
            painter.drawArc(arc_rect, start, 150 * 16)
            painter.restore()
            return

        clip_h = eye_h * open_ratio
        eye_rect = QRectF(x - eye_w * 0.5, y - clip_h * 0.5, eye_w, clip_h)
        clip_path = QPainterPath()
        clip_path.addEllipse(eye_rect)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(115, 58, 28, 65))
        painter.drawEllipse(eye_rect.adjusted(-1.5, -1.5, 1.5, 1.5))

        painter.save()
        painter.setClipPath(clip_path)

        painter.setBrush(QColor("#FFF9F2"))
        painter.drawEllipse(eye_rect)

        iris_rect = QRectF(x - 8.8, y - 9.2, 17.6, 18.4)
        iris_grad = QLinearGradient(x, y - 9.0, x, y + 9.0)
        iris_grad.setColorAt(0.0, _IRIS_BOTTOM)
        iris_grad.setColorAt(0.55, _IRIS_TOP)
        iris_grad.setColorAt(1.0, QColor("#73CBC0"))
        painter.setBrush(QBrush(iris_grad))
        painter.drawEllipse(iris_rect)

        painter.setBrush(_PUPIL)
        painter.drawEllipse(QRectF(x - 4.6, y - 6.8, 9.2, 13.6))

        if mood == Mood.EXCITED:
            star = QPainterPath()
            for k in range(8):
                a = k * (math.pi / 4.0) - math.pi * 0.5
                r = 5.4 if k % 2 == 0 else 2.2
                pt = QPointF(x - 1.5 + math.cos(a) * r, y - 2.0 + math.sin(a) * r)
                if k == 0:
                    star.moveTo(pt)
                else:
                    star.lineTo(pt)
            star.closeSubpath()
            painter.setBrush(QColor(255, 248, 185, 250))
            painter.drawPath(star)
        else:
            painter.setBrush(QColor(255, 255, 255, 240))
            painter.drawEllipse(QRectF(x - 4.8, y - 5.6, 5.2, 5.2))
            painter.setBrush(QColor(255, 255, 255, 170))
            painter.drawEllipse(QRectF(x + 1.8, y + 2.0, 2.8, 2.8))

        painter.restore()

        painter.setPen(QPen(QColor(58, 30, 14, 215), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(eye_rect.adjusted(0.0, -0.5, 0.0, 0.0), 15 * 16, 150 * 16)

        if mood == Mood.UPSET:
            brow_y = y - 14.0
            dy_inner = 4.5
            x1, x2 = (x - 9.0, x + 9.0)
            y1, y2 = (brow_y - 1.5, brow_y + dy_inner) if is_left else (brow_y + dy_inner, brow_y - 1.5)
            painter.setPen(QPen(QColor(92, 42, 18, 200), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        elif mood == Mood.FOCUSED:
            brow_y = y - 14.5
            y1, y2 = (brow_y + 0.5, brow_y + 2.2) if is_left else (brow_y + 2.2, brow_y + 0.5)
            painter.setPen(QPen(QColor(72, 38, 18, 195), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(x - 8.5, y1), QPointF(x + 8.5, y2))

        painter.restore()

    def _draw_nose_and_mouth(
        self, painter: QPainter, cx: float, y: float, frame: AnimationFrame, mood: Mood
    ) -> None:
        painter.save()

        nose = QPainterPath()
        nose.moveTo(cx - 5.8, y - 2.2)
        nose.quadTo(cx, y - 4.0, cx + 5.8, y - 2.2)
        nose.quadTo(cx + 4.8, y + 2.8, cx, y + 4.6)
        nose.quadTo(cx - 4.8, y + 2.8, cx - 5.8, y - 2.2)
        nose.closeSubpath()

        nose_grad = QLinearGradient(cx, y - 3.5, cx, y + 4.5)
        nose_grad.setColorAt(0.0, _NOSE_TOP)
        nose_grad.setColorAt(1.0, _NOSE_BOTTOM)
        painter.setPen(QPen(QColor(115, 52, 44, 150), 1.0))
        painter.setBrush(QBrush(nose_grad))
        painter.drawPath(nose)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 240, 235, 190))
        painter.drawEllipse(QRectF(cx - 2.6, y - 1.8, 3.0, 1.8))

        if frame.fall_amount > 0.55 or frame.dizzy_amount > 0.5 or mood == Mood.DIZZY:
            # Cute surprised little 'o' mouth when tumbling/dizzy
            painter.setPen(QPen(QColor(86, 48, 28, 210), 1.9))
            painter.setBrush(QColor(156, 82, 74, 175))
            painter.drawEllipse(QRectF(cx - 4.2, y + 6.5, 8.4, 7.6))
        elif mood == Mood.EXCITED:
            painter.setPen(QPen(QColor(86, 48, 28, 215), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(QColor(210, 102, 92, 200))
            grin = QPainterPath()
            grin.moveTo(cx - 9.5, y + 7.2)
            grin.quadTo(cx, y + 18.0, cx + 9.5, y + 7.2)
            grin.closeSubpath()
            painter.drawPath(grin)
        elif mood == Mood.BORED:
            painter.setPen(QPen(QColor(86, 48, 28, 205), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(cx - 7.5, y + 10.0), QPointF(cx + 7.5, y + 10.0))
        else:
            painter.setPen(QPen(QColor(86, 48, 28, 210), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            mouth = QPainterPath()
            mouth.moveTo(cx, y + 4.6)
            mouth.lineTo(cx, y + 7.4)
            if mood == Mood.UPSET:
                mouth.moveTo(cx - 9.0, y + 12.2)
                mouth.quadTo(cx, y + 6.5, cx + 9.0, y + 12.2)
            elif mood == Mood.SLEEPY:
                mouth.moveTo(cx - 4.0, y + 9.0)
                mouth.quadTo(cx, y + 12.2, cx + 4.0, y + 9.0)
            else:
                mouth.moveTo(cx, y + 7.4)
                mouth.quadTo(cx - 5.2, y + 13.4, cx - 10.2, y + 8.6)
                mouth.moveTo(cx, y + 7.4)
                mouth.quadTo(cx + 5.2, y + 13.4, cx + 10.2, y + 8.6)
            painter.drawPath(mouth)

        painter.restore()

    def _draw_whiskers(self, painter: QPainter, cx: float, y: float) -> None:
        painter.save()
        pen = QPen(QColor(102, 62, 34, 145), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for sign in (-1.0, 1.0):
            painter.drawLine(QPointF(cx + sign * 21.0, y + 1.0), QPointF(cx + sign * 44.0, y - 3.5))
            painter.drawLine(QPointF(cx + sign * 22.0, y + 5.0), QPointF(cx + sign * 46.0, y + 5.0))
            painter.drawLine(QPointF(cx + sign * 20.0, y + 9.0), QPointF(cx + sign * 41.0, y + 12.5))
        painter.restore()

    def _draw_dizzy_stars(
        self, painter: QPainter, cx: float, y: float, phase: float, amount: float
    ) -> None:
        painter.save()
        alpha = int(255 * max(0.0, min(1.0, amount)))

        # Subtle golden orbit halo
        painter.setPen(QPen(QColor(235, 185, 65, int(alpha * 0.45)), 1.5, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - 34.0, y - 9.0, 68.0, 18.0))

        for i in range(3):
            angle = phase + i * (2.0 * math.pi / 3.0)
            sx = cx + math.cos(angle) * 34.0
            sy = y + math.sin(angle) * 9.0
            depth = 0.72 + 0.28 * (math.sin(angle) + 1.0) * 0.5
            r = 7.5 * depth

            star = QPainterPath()
            for k in range(8):
                a = k * (math.pi / 4.0) - math.pi * 0.5
                rad = r if k % 2 == 0 else r * 0.42
                pt = QPointF(sx + math.cos(a) * rad, sy + math.sin(a) * rad)
                if k == 0:
                    star.moveTo(pt)
                else:
                    star.lineTo(pt)
            star.closeSubpath()

            painter.setPen(QPen(QColor(168, 108, 18, alpha), 1.0))
            painter.setBrush(QColor(255, 224, 102, alpha))
            painter.drawPath(star)

        painter.restore()

    def _draw_cheek_blush(self, painter: QPainter, cx: float, y: float) -> None:
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for sign in (-1.0, 1.0):
            grad = QRadialGradient(cx + sign * 30.0, y, 10.0)
            grad.setColorAt(0.0, QColor(244, 128, 120, 130))
            grad.setColorAt(1.0, QColor(244, 128, 120, 0))
            painter.setBrush(QBrush(grad))
            painter.drawEllipse(QRectF(cx + sign * 30.0 - 10.0, y - 6.0, 20.0, 12.0))
        painter.restore()

    def _draw_focused_glasses(self, painter: QPainter, cx: float, y: float) -> None:
        painter.save()
        frame_pen = QPen(QColor(46, 54, 68, 225), 2.1)
        painter.setPen(frame_pen)
        painter.setBrush(QColor(205, 232, 245, 52))
        painter.drawEllipse(QRectF(cx - 33.5, y - 12.0, 25.0, 24.0))
        painter.drawEllipse(QRectF(cx + 8.5, y - 12.0, 25.0, 24.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(cx - 8.5, y - 2.0), QPointF(cx + 8.5, y - 2.0))
        painter.restore()

    def _draw_sleepy_zzz(self, painter: QPainter, x: float, y: float, phase: float) -> None:
        painter.save()
        font = painter.font()
        font.setBold(True)
        for idx, size in enumerate((10, 12, 14)):
            drift = (phase * 0.7 + idx * 0.33) % 1.0
            alpha = int(230 * (1.0 - abs(drift - 0.5) * 1.4))
            alpha = max(60, min(235, alpha))
            font.setPointSize(size)
            painter.setFont(font)
            painter.setPen(QColor(72, 108, 145, alpha))
            painter.drawText(QPointF(x + idx * 8.0 + math.sin(phase + idx) * 2.0, y - drift * 22.0 - idx * 8.0), "z" if idx == 0 else "Z")
        painter.restore()

    def _draw_upset_puff(self, painter: QPainter, x: float, y: float, phase: float) -> None:
        painter.save()
        pulse = 0.88 + 0.14 * math.sin(phase * 6.0)
        painter.translate(x, y)
        painter.scale(pulse, pulse)
        painter.setPen(QPen(QColor(185, 54, 42, 220), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for angle in (0, 90, 180, 270):
            painter.save()
            painter.rotate(angle)
            painter.drawArc(QRectF(2.5, 2.5, 8.0, 8.0), 110 * 16, 110 * 16)
            painter.restore()
        painter.restore()

    def _apply_skin(self, skin: SkinPalette) -> None:
        global _FUR_LIGHT, _FUR_MID, _FUR_DEEP, _FUR_SHADOW, _STRIPE
        global _CREAM_LIGHT, _CREAM_MID, _CREAM_SHADOW
        global _EAR_INNER_TOP, _EAR_INNER_BOTTOM
        global _COLLAR_LIGHT, _COLLAR_DARK, _IRIS_TOP, _IRIS_BOTTOM, _OUTLINE
        _FUR_LIGHT = skin.fur_light
        _FUR_MID = skin.fur_mid
        _FUR_DEEP = skin.fur_deep
        _FUR_SHADOW = skin.fur_shadow
        _STRIPE = skin.stripe
        _CREAM_LIGHT = skin.cream_light
        _CREAM_MID = skin.cream_mid
        _CREAM_SHADOW = skin.cream_shadow
        _EAR_INNER_TOP = skin.ear_inner_top
        _EAR_INNER_BOTTOM = skin.ear_inner_bottom
        _COLLAR_LIGHT = skin.collar_light
        _COLLAR_DARK = skin.collar_dark
        _IRIS_TOP = skin.iris_top
        _IRIS_BOTTOM = skin.iris_bottom
        _OUTLINE = skin.outline

    def _draw_pet_hearts(
        self, painter: QPainter, cx: float, y: float, phase: float, amount: float
    ) -> None:
        painter.save()
        alpha = int(245 * max(0.0, min(1.0, amount)))
        painter.setPen(Qt.PenStyle.NoPen)
        for i, offset_x in enumerate((-26.0, 0.0, 26.0)):
            lift = ((phase * 0.9 + i * 0.32) % 1.0) * 26.0
            hx = cx + offset_x + math.sin(phase * 3.0 + i) * 3.0
            hy = y - lift
            s = 7.5 if i == 1 else 5.8
            heart = QPainterPath()
            heart.moveTo(hx, hy + s * 0.5)
            heart.cubicTo(hx - s * 1.2, hy - s * 0.4, hx - s * 0.6, hy - s * 1.3, hx, hy - s * 0.4)
            heart.cubicTo(hx + s * 0.6, hy - s * 1.3, hx + s * 1.2, hy - s * 0.4, hx, hy + s * 0.5)
            painter.setBrush(QColor(238, 102, 118, alpha))
            painter.drawPath(heart)
        painter.restore()

    def _draw_fish_treat(
        self, painter: QPainter, cx: float, y: float, phase: float, amount: float
    ) -> None:
        painter.save()
        bob = math.sin(phase * 14.0) * 2.5
        alpha = int(255 * max(0.0, min(1.0, amount)))
        painter.translate(cx, y + bob)
        painter.setPen(QPen(QColor(68, 96, 128, alpha), 1.4))
        painter.setBrush(QColor(135, 195, 232, alpha))
        # Cute little fish body + tail
        painter.drawEllipse(QRectF(-13.0, -7.0, 24.0, 14.0))
        tail = QPainterPath()
        tail.moveTo(10.0, 0.0)
        tail.lineTo(19.0, -7.5)
        tail.lineTo(19.0, 7.5)
        tail.closeSubpath()
        painter.drawPath(tail)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(28, 42, 60, alpha))
        painter.drawEllipse(QRectF(-8.0, -2.2, 3.0, 3.0))
        painter.restore()
