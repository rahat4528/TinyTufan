"""Original procedural character skin packs for TinyTufan (default: ginger tabby)."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor


@dataclass(frozen=True)
class SkinPalette:
    """Color palette for an original TinyTufan character pack."""

    id: str
    name: str
    fur_light: QColor
    fur_mid: QColor
    fur_deep: QColor
    fur_shadow: QColor
    stripe: QColor
    cream_light: QColor
    cream_mid: QColor
    cream_shadow: QColor
    ear_inner_top: QColor
    ear_inner_bottom: QColor
    collar_light: QColor
    collar_dark: QColor
    iris_top: QColor
    iris_bottom: QColor
    outline: QColor


SKINS: dict[str, SkinPalette] = {
    "ginger": SkinPalette(
        id="ginger",
        name="Tufan (Ginger)",
        fur_light=QColor("#F8B675"),
        fur_mid=QColor("#E58A3E"),
        fur_deep=QColor("#B95B22"),
        fur_shadow=QColor("#8D3D15"),
        stripe=QColor("#9C481B"),
        cream_light=QColor("#FFF7EC"),
        cream_mid=QColor("#F3DEC3"),
        cream_shadow=QColor("#D8B894"),
        ear_inner_top=QColor("#F4B2A0"),
        ear_inner_bottom=QColor("#D97A6C"),
        collar_light=QColor("#355F7D"),
        collar_dark=QColor("#1C3446"),
        iris_top=QColor("#3B9E92"),
        iris_bottom=QColor("#194F4B"),
        outline=QColor(94, 46, 20, 145),
    ),
    "midnight": SkinPalette(
        id="midnight",
        name="Midnight (Tuxedo)",
        fur_light=QColor("#5C6473"),
        fur_mid=QColor("#3A414E"),
        fur_deep=QColor("#232833"),
        fur_shadow=QColor("#14171F"),
        stripe=QColor("#2A303C"),
        cream_light=QColor("#FFFFFF"),
        cream_mid=QColor("#E6EAF0"),
        cream_shadow=QColor("#C2C9D6"),
        ear_inner_top=QColor("#E8A5AE"),
        ear_inner_bottom=QColor("#BA6F7D"),
        collar_light=QColor("#C94A4A"),
        collar_dark=QColor("#7D2222"),
        iris_top=QColor("#E6B33E"),
        iris_bottom=QColor("#946312"),
        outline=QColor(22, 26, 36, 175),
    ),
    "cloud": SkinPalette(
        id="cloud",
        name="Cloud (Snow)",
        fur_light=QColor("#FFFDF9"),
        fur_mid=QColor("#ECE6DD"),
        fur_deep=QColor("#C9BFB2"),
        fur_shadow=QColor("#A39788"),
        stripe=QColor("#B6AA9C"),
        cream_light=QColor("#FFFFFF"),
        cream_mid=QColor("#F7F3EC"),
        cream_shadow=QColor("#DED6CA"),
        ear_inner_top=QColor("#F5C2C4"),
        ear_inner_bottom=QColor("#D98E94"),
        collar_light=QColor("#4C9B8E"),
        collar_dark=QColor("#245E56"),
        iris_top=QColor("#5AA7D6"),
        iris_bottom=QColor("#225C87"),
        outline=QColor(115, 102, 88, 140),
    ),
}

DEFAULT_SKIN_ID = "ginger"


def get_skin(skin_id: str) -> SkinPalette:
    return SKINS.get(skin_id.strip().lower(), SKINS[DEFAULT_SKIN_ID])
