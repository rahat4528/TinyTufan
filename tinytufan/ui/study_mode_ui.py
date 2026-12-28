"""Study Mode launcher dialog, unclosable floating Study Bar, and exit confirmation."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from tinytufan.features.study_mode import (
    StudyModeController,
    WindowCandidate,
    describe_preferred_reader,
)
from tinytufan.ui.speech_bubble import choose_bilingual_font
from tinytufan.ui.theme import (
    BG_DARK,
    BG_LIGHT,
    CREAM,
    INK,
    ORANGE,
    TEAL,
    danger_button_style,
    dialog_stylesheet,
    secondary_button_style,
)


def format_elapsed(seconds: float) -> str:
    """Format elapsed seconds as HH:MM:SS."""
    total = max(0, int(seconds))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}"


class StudyLauncherDialog(QDialog):
    """Lets the user open a .pdf file or attach to an already-open standalone PDF window."""

    def __init__(
        self,
        controller: StudyModeController,
        last_pdf_path: str = "",
        last_reader_exe: str = "",
        dark_mode: bool = False,
        reattach_only_notice: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._controller = controller
        self._dark_mode = dark_mode
        self.selected_result: tuple[str, ...] | None = None

        self.setWindowTitle("Start Study Mode" if not reattach_only_notice else "PDF Closed — Reopen or Re-attach")
        self.setMinimumWidth(480)
        self.setStyleSheet(dialog_stylesheet(dark_mode))
        self.setFont(choose_bilingual_font(9))

        root = QVBoxLayout(self)
        root.setSpacing(10)

        intro_text = (
            "Your tracked PDF window was closed. Pick a PDF file to reopen or attach to another PDF reader window "
            "(Study Mode stays active until you click Exit Study Mode)."
            if reattach_only_notice
            else "Study Mode locks TinyTufan menus/games, keeps the Deshi rooster perched quietly with "
            "water/eye/posture break reminders, and keeps your PDF reader focused. "
            "Regular multi-tab browser windows are blocked."
        )
        intro = QLabel(intro_text, self)
        intro.setWordWrap(True)
        root.addWidget(intro)

        self._rb_file = QRadioButton("Open a PDF file", self)
        self._rb_window = QRadioButton("Attach to an already-open PDF reader window", self)
        self._rb_file.setChecked(True)
        root.addWidget(self._rb_file)

        file_row = QHBoxLayout()
        self._pdf_edit = QLineEdit(last_pdf_path, self)
        self._pdf_edit.setPlaceholderText("Choose a .pdf file to study...")
        browse_pdf = QPushButton("Browse PDF...", self)
        browse_pdf.setStyleSheet(secondary_button_style(dark_mode))
        browse_pdf.clicked.connect(self._on_browse_pdf)
        file_row.addWidget(self._pdf_edit, 1)
        file_row.addWidget(browse_pdf)
        root.addLayout(file_row)

        reader_row = QHBoxLayout()
        self._reader_edit = QLineEdit(last_reader_exe, self)
        self._reader_edit.setPlaceholderText("Optional reader .exe (auto-detects PDF reader)")
        browse_reader = QPushButton("Reader...", self)
        browse_reader.setStyleSheet(secondary_button_style(dark_mode))
        browse_reader.clicked.connect(self._on_browse_reader)
        reader_row.addWidget(self._reader_edit, 1)
        reader_row.addWidget(browse_reader)
        root.addLayout(reader_row)

        self._reader_hint = QLabel(self)
        self._reader_hint.setWordWrap(True)
        self._reader_edit.textChanged.connect(self._update_reader_hint)
        self._update_reader_hint()
        root.addWidget(self._reader_hint)

        root.addSpacing(4)
        win_hdr = QHBoxLayout()
        win_hdr.addWidget(self._rb_window, 1)
        refresh_btn = QPushButton("Refresh", self)
        refresh_btn.setStyleSheet(secondary_button_style(dark_mode))
        refresh_btn.clicked.connect(self._refresh_windows)
        win_hdr.addWidget(refresh_btn)
        root.addLayout(win_hdr)

        self._win_list = QListWidget(self)
        self._win_list.setMinimumHeight(130)
        self._win_list.itemClicked.connect(lambda _item: self._rb_window.setChecked(True))
        root.addWidget(self._win_list)

        self._rb_file.toggled.connect(self._sync_enabled)
        self._refresh_windows()
        if not last_pdf_path and self._win_list.count() > 0:
            item0 = self._win_list.item(0)
            if item0 is not None and isinstance(item0.data(Qt.ItemDataRole.UserRole), WindowCandidate):
                self._rb_window.setChecked(True)
        self._sync_enabled()

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancel", self)
        cancel_btn.setStyleSheet(secondary_button_style(dark_mode))
        cancel_btn.clicked.connect(self.reject)
        start_btn = QPushButton("Start Study Mode" if not reattach_only_notice else "Resume PDF", self)
        start_btn.clicked.connect(self._on_accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(start_btn)
        root.addLayout(btns)

    def _update_reader_hint(self) -> None:
        label, is_app = describe_preferred_reader(self._reader_edit.text().strip() or None)
        if is_app:
            self._reader_hint.setText(f"Will open with: {label} (no tab bar or address bar).")
        else:
            self._reader_hint.setText(f"Will open with: {label}.")

    def _sync_enabled(self) -> None:
        use_file = self._rb_file.isChecked()
        self._pdf_edit.setEnabled(use_file)
        self._reader_edit.setEnabled(use_file)
        self._win_list.setEnabled(not use_file)

    def _on_browse_pdf(self) -> None:
        start_dir = str(Path(self._pdf_edit.text()).parent) if self._pdf_edit.text().strip() else ""
        path, _ = QFileDialog.getOpenFileName(
            self, "Select PDF to Study", start_dir, "PDF Documents (*.pdf)"
        )
        if path:
            self._pdf_edit.setText(path)
            self._rb_file.setChecked(True)

    def _on_browse_reader(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select PDF Reader Executable", "", "Programs (*.exe)"
        )
        if path:
            self._reader_edit.setText(path)

    def _refresh_windows(self) -> None:
        self._win_list.clear()
        candidates = self._controller.list_open_pdf_windows()
        if not candidates:
            placeholder = QListWidgetItem("No standalone PDF reader windows detected right now.")
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self._win_list.addItem(placeholder)
            return
        for cand in candidates:
            tag = "[PDF Reader]" if cand.is_standalone_pdf else "[PDF Window]"
            item = QListWidgetItem(f"{tag} {cand.title} ({cand.process_name})")
            item.setData(Qt.ItemDataRole.UserRole, cand)
            self._win_list.addItem(item)
        self._win_list.setCurrentRow(0)

    def _on_accept(self) -> None:
        if self._rb_file.isChecked():
            pdf = self._pdf_edit.text().strip()
            if not pdf:
                QMessageBox.information(self, "Study Mode", "Please choose a .pdf file first.")
                return
            self.selected_result = ("file", pdf, self._reader_edit.text().strip())
            self.accept()
            return
        item = self._win_list.currentItem()
        cand = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if not isinstance(cand, WindowCandidate):
            QMessageBox.information(self, "Study Mode", "Please select an open PDF reader window.")
            return
        self.selected_result = ("window", cand)
        self.accept()


class StudyBarWindow(QWidget):
    """Compact always-on-top unclosable floating Study Bar with timer and Exit button."""

    refocus_requested = Signal()
    exit_requested = Signal()

    def __init__(self, dark_mode: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._locked = True
        self._drag_offset: QPoint | None = None

        self.setWindowTitle("TinyTufan Study Mode")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setFont(choose_bilingual_font(9))
        self.apply_theme(dark_mode)

        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 12, 6)
        row.setSpacing(10)

        self._badge = QLabel("STUDY MODE", self)
        self._badge.setStyleSheet(
            f"background: {TEAL}; color: #FFFFFF; border-radius: 6px; padding: 3px 8px; font-weight: 700;"
        )
        self._target_label = QLabel("PDF Locked", self)
        self._target_label.setMaximumWidth(210)
        self._timer_label = QLabel("00:00:00", self)
        self._timer_label.setStyleSheet("font-weight: 700;")
        self._status_label = QLabel("", self)

        self._refocus_btn = QPushButton("Bring PDF to Front", self)
        self._refocus_btn.setStyleSheet(secondary_button_style(dark_mode))
        self._refocus_btn.clicked.connect(self.refocus_requested.emit)

        self._exit_btn = QPushButton("Exit Study Mode", self)
        self._exit_btn.setStyleSheet(danger_button_style())
        self._exit_btn.clicked.connect(self.exit_requested.emit)

        row.addWidget(self._badge)
        row.addWidget(self._target_label)
        row.addWidget(self._timer_label)
        row.addWidget(self._status_label)
        row.addWidget(self._refocus_btn)
        row.addWidget(self._exit_btn)

    def apply_theme(self, dark_mode: bool) -> None:
        bg = BG_DARK if dark_mode else BG_LIGHT
        fg = CREAM if dark_mode else INK
        self.setStyleSheet(
            f"StudyBarWindow {{ background: {bg}; border: 2px solid {ORANGE}; border-radius: 10px; }}"
            f"QLabel {{ color: {fg}; background: transparent; }}"
        )

    def set_locked(self, locked: bool) -> None:
        self._locked = bool(locked)

    def set_target_name(self, name: str) -> None:
        clean = name.strip() or "PDF"
        if len(clean) > 30:
            clean = clean[:27] + "..."
        self._target_label.setText(clean)

    def set_elapsed(self, seconds: float, refocus_count: int = 0) -> None:
        self._timer_label.setText(format_elapsed(seconds))
        if refocus_count > 0:
            self._status_label.setText(f"Refocused: {refocus_count}")
        else:
            self._status_label.setText("")

    def place_top_center(self) -> None:
        self.adjustSize()
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = avail.left() + (avail.width() - self.width()) // 2
        y = avail.top() + 8
        self.move(x, y)

    def show_status_hint(self, text: str) -> None:
        self._status_label.setText(text)

    def keyPressEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._locked and event.key() == Qt.Key.Key_Escape:
            self.show_status_hint("Click 'Exit Study Mode'")
            event.ignore()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._locked:
            self.show_status_hint("Click 'Exit Study Mode'")
            event.ignore()
            return
        super().closeEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt override)
        self._drag_offset = None
        super().mouseReleaseEvent(event)


def confirm_exit_study_mode(
    parent: QWidget | None,
    elapsed_str: str,
    dark_mode: bool = False,
) -> bool:
    """Ask for Yes/No confirmation before exiting Study Mode."""
    box = QMessageBox(parent)
    box.setWindowTitle("Exit Study Mode?")
    box.setWindowFlags(box.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    box.setStyleSheet(dialog_stylesheet(dark_mode))
    box.setFont(choose_bilingual_font(9))
    box.setText(
        f"Are you sure you want to exit Study Mode?\n\n"
        f"Elapsed study time: {elapsed_str}\n"
        "(Completed whole minutes are saved to Focus Statistics.)"
    )
    yes_btn = box.addButton("Yes, Exit", QMessageBox.ButtonRole.AcceptRole)
    no_btn = box.addButton("Stay in Study Mode", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(no_btn)
    box.exec()
    return box.clickedButton() is yes_btn
