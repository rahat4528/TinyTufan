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
    ) -> None:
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

        # 1. Soft contact shadow beneath perch / legs
        self._draw_shadow(painter, cx, 198.0, breath)

        # 2. Animated tail behind the body
        self._draw_tail(painter, cx + 24.0, 166.0 + breath * 0.6, frame)

        # 3. Dangling back legs (swing alternately while perched)
        self._draw_dangling_leg(
            painter, cx - 22.0, 178.0 + breath * 0.35, frame.leg_swing_left, is_left=True
        )
        self._draw_dangling_leg(
            painter, cx + 22.0, 178.0 + breath * 0.35, frame.leg_swing_right, is_left=False
        )

        # 4. Soft torso with breathing scale and warm chest bib
        self._draw_body(painter, cx, 152.0 + breath, frame)

        # 5. Masculine signature collar + brass tag
        self._draw_collar(painter, cx, 128.0 + breath * 0.9)

        # 6. Front paws resting neatly forward on the perch edge
        self._draw_front_paw(painter, cx - 24.0, 179.0 + breath * 0.45, tilt=-4.0)
        self._draw_front_paw(painter, cx + 24.0, 179.0 + breath * 0.45, tilt=4.0)

        # 7. Head + ears + face (subtle bob following breathing)
        head_y = 88.0 + breath * 1.15
        self._draw_head_group(painter, cx, head_y, frame, mood)

        painter.restore()

    def _draw_shadow(self, painter: QPainter, cx: float, y: float, breath: float) -> None:
        rx = 50.0 - breath * 0.8
        ry = 11.0
        grad = QRadialGradient(cx, y, rx)
        grad.setColorAt(0.0, QColor(32, 22, 16, 78))
        grad.setColorAt(0.6, QColor(32, 22, 16, 30))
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

        # Subtle drop shadow behind tail
        painter.save()
        painter.translate(2.0, 4.0)
        shadow_pen = QPen(QColor(35, 18, 8, 42), 18.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(shadow_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.restore()

        # Soft outline
        outline_pen = QPen(_OUTLINE, 18.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(outline_pen)
        painter.drawPath(path)

        # Fur body gradient along tail
        grad = QLinearGradient(p0, p3)
        grad.setColorAt(0.0, _FUR_DEEP)
        grad.setColorAt(0.42, _FUR_MID)
        grad.setColorAt(0.75, _FUR_LIGHT)
        grad.setColorAt(1.0, _CREAM_LIGHT)
        tail_pen = QPen(QBrush(grad), 15.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(tail_pen)
        painter.drawPath(path)

        # Soft stripe bands across tail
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

        # Leg cylinder with soft 3D horizontal gradient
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

        # Fluffy cream paw at the bottom
        paw_rect = QRectF(-12.0, 28.0, 24.0, 17.0)
        paw_grad = QRadialGradient(-3.0, 32.0, 16.0)
        paw_grad.setColorAt(0.0, _CREAM_LIGHT)
        paw_grad.setColorAt(0.7, _CREAM_MID)
        paw_grad.setColorAt(1.0, _CREAM_SHADOW)
        painter.setBrush(QBrush(paw_grad))
        painter.drawEllipse(paw_rect)

        # Subtle toe lines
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

        # Soft flank tabby stripes clipped inside the torso
        painter.save()
        painter.setClipPath(body_path)
        stripe_pen = QPen(QColor(150, 68, 24, 105), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(stripe_pen)
        painter.drawArc(QRectF(-56.0, -8.0, 30.0, 16.0), -30 * 16, 80 * 16)
        painter.drawArc(QRectF(-58.0, 8.0, 34.0, 18.0), -25 * 16, 75 * 16)
        painter.drawArc(QRectF(26.0, -8.0, 30.0, 16.0), 130 * 16, 80 * 16)
        painter.drawArc(QRectF(24.0, 8.0, 34.0, 18.0), 130 * 16, 75 * 16)
        painter.restore()

        # Soft cream chest bib / belly
        bib_grad = QRadialGradient(-5.0, -2.0, 34.0)
        bib_grad.setColorAt(0.0, _CREAM_LIGHT)
        bib_grad.setColorAt(0.75, _CREAM_MID)
        bib_grad.setColorAt(1.0, _CREAM_SHADOW)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bib_grad))
        painter.drawEllipse(QRectF(-23.0, -20.0, 46.0, 50.0))

        # Subtle warm specular highlight on upper-left shoulder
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

        # Round brass tag with 3D sheen
        tag_rect = QRectF(cx - 7.5, y + 4.5, 15.0, 15.0)
        tag_grad = QRadialGradient(cx - 2.5, y + 9.0, 9.5)
        tag_grad.setColorAt(0.0, _GOLD_LIGHT)
        tag_grad.setColorAt(0.65, _GOLD_MID)
        tag_grad.setColorAt(1.0, _GOLD_DARK)
        painter.setPen(QPen(QColor(115, 76, 16, 190), 1.3))
        painter.setBrush(QBrush(tag_grad))
        painter.drawEllipse(tag_rect)

        # Tiny specular glint on tag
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
        # Ears and cheek tufts behind head contour
        self._draw_ear(painter, cx - 34.0, cy - 30.0, is_left=True, twitch=frame.ear_twitch_left)
        self._draw_ear(painter, cx + 34.0, cy - 30.0, is_left=False, twitch=frame.ear_twitch_right)
        self._draw_cheek_tufts(painter, cx, cy + 4.0)

        # Head base (slightly broad, cute plush cheeks)
        head_rect = QRectF(cx - 50.0, cy - 44.0, 100.0, 86.0)
        head_grad = QRadialGradient(cx - 16.0, cy - 22.0, 68.0)
        head_grad.setColorAt(0.0, _FUR_LIGHT)
        head_grad.setColorAt(0.56, _FUR_MID)
        head_grad.setColorAt(0.92, _FUR_DEEP)
        head_grad.setColorAt(1.0, _FUR_SHADOW)

        painter.setPen(QPen(_OUTLINE, 1.8))
        painter.setBrush(QBrush(head_grad))
        painter.drawEllipse(head_rect)

        # Soft forehead tabby "M" stripes
        self._draw_forehead_stripes(painter, cx, cy - 28.0)

        # Cream rounded muzzle pads
        muzzle_grad = QRadialGradient(cx - 4.0, cy + 12.0, 28.0)
        muzzle_grad.setColorAt(0.0, _CREAM_LIGHT)
        muzzle_grad.setColorAt(0.78, _CREAM_MID)
        muzzle_grad.setColorAt(1.0, _CREAM_SHADOW)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(muzzle_grad))
        painter.drawEllipse(QRectF(cx - 24.0, cy + 3.0, 48.0, 32.0))

        # Eyes (animated blink + warm teal iris + catchlights)
        self._draw_eye(painter, cx - 21.0, cy - 3.0, frame.blink_amount, mood, is_left=True)
        self._draw_eye(painter, cx + 21.0, cy - 3.0, frame.blink_amount, mood, is_left=False)

        # Nose & friendly cute cat smile
        self._draw_nose_and_mouth(painter, cx, cy + 11.0, mood)

        # Crisp soft whiskers
        self._draw_whiskers(painter, cx, cy + 13.0)

        # Subtle top-left glossy rim highlight for soft 3D feel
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
        blink_amount: float,
        mood: Mood,
        is_left: bool,
    ) -> None:
        painter.save()
        eye_w = 21.0
        eye_h = 22.0

        # Subtle eyelid close during blink
        open_ratio = max(0.08, 1.0 - blink_amount)
        if blink_amount >= 0.85:
            # Cute closed curved eye line
            painter.setPen(QPen(QColor(64, 34, 18, 220), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            arc_rect = QRectF(x - eye_w * 0.48, y - 3.0, eye_w * 0.96, 10.0)
            painter.drawArc(arc_rect, 15 * 16, 150 * 16)
            painter.restore()
            return

        # Clip to current open eye ellipse
        clip_h = eye_h * open_ratio
        eye_rect = QRectF(x - eye_w * 0.5, y - clip_h * 0.5, eye_w, clip_h)
        clip_path = QPainterPath()
        clip_path.addEllipse(eye_rect)

        # Eye socket shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(115, 58, 28, 65))
        painter.drawEllipse(eye_rect.adjusted(-1.5, -1.5, 1.5, 1.5))

        painter.save()
        painter.setClipPath(clip_path)

        # Soft sclera rim
        painter.setBrush(QColor("#FFF9F2"))
        painter.drawEllipse(eye_rect)

        # Warm teal-emerald iris
        iris_rect = QRectF(x - 8.8, y - 9.2, 17.6, 18.4)
        iris_grad = QLinearGradient(x, y - 9.0, x, y + 9.0)
        iris_grad.setColorAt(0.0, _IRIS_BOTTOM)
        iris_grad.setColorAt(0.55, _IRIS_TOP)
        iris_grad.setColorAt(1.0, QColor("#73CBC0"))
        painter.setBrush(QBrush(iris_grad))
        painter.drawEllipse(iris_rect)

        # Dark vertical-oval pupil
        painter.setBrush(_PUPIL)
        painter.drawEllipse(QRectF(x - 4.6, y - 6.8, 9.2, 13.6))

        # Bright primary and secondary specular catchlights
        painter.setBrush(QColor(255, 255, 255, 240))
        painter.drawEllipse(QRectF(x - 4.8, y - 5.6, 5.2, 5.2))
        painter.setBrush(QColor(255, 255, 255, 170))
        painter.drawEllipse(QRectF(x + 1.8, y + 2.0, 2.8, 2.8))

        painter.restore()

        # Crisp upper lash/brow line for masculine expressive charm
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

        painter.restore()

    def _draw_nose_and_mouth(
        self, painter: QPainter, cx: float, y: float, mood: Mood
    ) -> None:
        painter.save()

        # Rounded triangular nose with soft gradient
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

        # Tiny specular dot on nose
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 240, 235, 190))
        painter.drawEllipse(QRectF(cx - 2.6, y - 1.8, 3.0, 1.8))

        # Expressive cat mouth
        painter.setPen(QPen(QColor(86, 48, 28, 210), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        mouth = QPainterPath()
        mouth.moveTo(cx, y + 4.6)
        mouth.lineTo(cx, y + 7.4)
        if mood == Mood.UPSET:
            mouth.moveTo(cx - 9.0, y + 12.2)
            mouth.quadTo(cx, y + 6.5, cx + 9.0, y + 12.2)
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
