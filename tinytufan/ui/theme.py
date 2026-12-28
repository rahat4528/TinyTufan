"""Unified WCAG AA light/dark theme tokens and dialog z-order helper for TinyTufan."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

# Approved palette (verified WCAG AA >= 4.5:1 for normal text):
#   ink #3A2A20 on bg #FFF8EF (13.01:1) and cream #FFE6C4 (11.34:1)
#   white #FFFFFF on teal #1F7A70 (5.15:1) and red #B8472E (5.28:1)
ORANGE = "#F59A3C"
CREAM = "#FFE6C4"
INK = "#3A2A20"
BG_LIGHT = "#FFF8EF"
CARD_LIGHT = "#FFFDF9"
TEAL = "#1F7A70"
TEAL_HOVER = "#18625A"
RED = "#B8472E"
RED_HOVER = "#963823"

BG_DARK = "#1F1A17"
CARD_DARK = "#2B231E"
BORDER_DARK = "#5C473A"


def dialog_stylesheet(dark_mode: bool = False) -> str:
    """Return a WCAG-AA-compliant stylesheet for TinyTufan dialogs."""
    if dark_mode:
        return (
            f"QDialog {{ background: {BG_DARK}; color: {BG_LIGHT}; }}"
            f"QScrollArea, QScrollArea > QWidget > QWidget {{ background: {CARD_DARK}; border: none; color: {BG_LIGHT}; }}"
            f"QLabel, QCheckBox, QRadioButton {{ color: {BG_LIGHT}; background: transparent; }}"
            f"QRadioButton::indicator {{ width: 15px; height: 15px; border: 1.5px solid {ORANGE}; border-radius: 8px; background: #241D19; }}"
            f"QRadioButton::indicator:checked {{ background: {TEAL}; border-color: {TEAL}; }}"
            f"QCheckBox::indicator {{ width: 15px; height: 15px; border: 1.5px solid {ORANGE}; border-radius: 3px; background: #241D19; }}"
            f"QCheckBox::indicator:checked {{ background: {TEAL}; border-color: {TEAL}; }}"
            f"QTabWidget::pane {{ border: 1.5px solid {BORDER_DARK}; border-radius: 8px; background: {CARD_DARK}; }}"
            f"QTabBar::tab {{ background: #362B24; color: {CREAM}; padding: 6px 14px; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; }}"
            f"QTabBar::tab:selected {{ background: {TEAL}; color: #FFFFFF; font-weight: 600; }}"
            f"QLineEdit, QSpinBox, QComboBox, QDateTimeEdit, QListWidget, QTextBrowser {{ background: #241D19; color: {BG_LIGHT}; border: 1.3px solid {BORDER_DARK}; border-radius: 6px; padding: 4px; }}"
            f"QComboBox QAbstractItemView {{ background: #241D19; color: {BG_LIGHT}; selection-background-color: {TEAL}; selection-color: #FFFFFF; }}"
            f"QPushButton {{ background: {TEAL}; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {TEAL_HOVER}; }}"
        )
    return (
        f"QDialog {{ background: {BG_LIGHT}; color: {INK}; }}"
        f"QScrollArea, QScrollArea > QWidget > QWidget {{ background: {CARD_LIGHT}; border: none; color: {INK}; }}"
        f"QLabel, QCheckBox, QRadioButton {{ color: {INK}; background: transparent; }}"
        f"QRadioButton::indicator {{ width: 15px; height: 15px; border: 1.5px solid {ORANGE}; border-radius: 8px; background: #FFFFFF; }}"
        f"QRadioButton::indicator:checked {{ background: {TEAL}; border-color: {TEAL}; }}"
        f"QCheckBox::indicator {{ width: 15px; height: 15px; border: 1.5px solid {ORANGE}; border-radius: 3px; background: #FFFFFF; }}"
        f"QCheckBox::indicator:checked {{ background: {TEAL}; border-color: {TEAL}; }}"
        f"QTabWidget::pane {{ border: 1.5px solid {ORANGE}; border-radius: 8px; background: {CARD_LIGHT}; }}"
        f"QTabBar::tab {{ background: {CREAM}; color: {INK}; padding: 6px 14px; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; }}"
        f"QTabBar::tab:selected {{ background: {TEAL}; color: #FFFFFF; font-weight: 600; }}"
        f"QLineEdit, QSpinBox, QComboBox, QDateTimeEdit, QListWidget, QTextBrowser {{ background: #FFFFFF; color: {INK}; border: 1.3px solid {ORANGE}; border-radius: 6px; padding: 4px; }}"
        f"QComboBox QAbstractItemView {{ background: #FFFFFF; color: {INK}; selection-background-color: {TEAL}; selection-color: #FFFFFF; }}"
        f"QPushButton {{ background: {TEAL}; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 12px; font-weight: 600; }}"
        f"QPushButton:hover {{ background: {TEAL_HOVER}; }}"
    )


def danger_button_style() -> str:
    return f"background: {RED}; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 12px; font-weight: 600;"


def secondary_button_style(dark_mode: bool = False) -> str:
    if dark_mode:
        return f"background: #4A3B31; color: {CREAM}; border: none; border-radius: 8px; padding: 6px 12px; font-weight: 600;"
    return f"background: {CREAM}; color: {INK}; border: 1px solid {ORANGE}; border-radius: 8px; padding: 6px 12px; font-weight: 600;"


def bring_dialog_to_front(dialog: QDialog, stay_on_top: bool = True) -> None:
    """Ensure a dialog surfaces reliably above other desktop windows."""
    if stay_on_top:
        dialog.setWindowFlags(dialog.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
