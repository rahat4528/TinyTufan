"""Clean, scannable, scrollable Settings window for Tufan (Deshi Rooster edition)."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import datetime, timedelta

from PySide6.QtCore import QDateTime, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from tufan.features.ai_chat import SUPPORTED_MODELS
from tufan.monitors.eye_tracker import is_opencv_available
from tufan.storage.backup import BackupError, export_backup, restore_backup
from tufan.storage.database import WEEKDAY_NAMES, AppSettings, Storage, parse_weekly_days
from tufan.ui.speech_bubble import choose_bilingual_font
from tufan.ui.theme import danger_button_style, dialog_stylesheet, secondary_button_style
from tufan.voice.animal_audio import RoosterSoundManager, resolve_rooster_sounds_dir


def _scrollable(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidget(widget)
    return area


class SettingsWindow(QDialog):
    """5 calm, uncluttered tabs: General, Sound, Focus & Alerts, Reminders, Extras & Backup."""

    settings_saved = Signal(AppSettings)
    test_voice_requested = Signal(str, AppSettings)  # "en" or "bn"
    test_sound_requested = Signal(int, bool)         # (volume, muted)
    check_updates_requested = Signal(AppSettings)
    backup_restored = Signal()
    guide_requested = Signal()

    def __init__(
        self,
        storage: Storage,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self._settings = settings

        self.setWindowTitle("Tufan Settings")
        self.setMinimumSize(480, 440)
        self.resize(520, 500)
        self.setStyleSheet(dialog_stylesheet(settings.dark_mode))
        self.setFont(choose_bilingual_font(9))

        tabs = QTabWidget(self)
        self._tabs = tabs
        tabs.addTab(_scrollable(self._build_general_tab()), "General")
        tabs.addTab(_scrollable(self._build_sound_tab()), "Sound")
        tabs.addTab(_scrollable(self._build_timers_tab()), "Focus && Alerts")
        tabs.addTab(_scrollable(self._build_reminders_tab()), "Reminders")
        tabs.addTab(_scrollable(self._build_extras_tab()), "Extras && Backup")

        save_btn = QPushButton("Save", self)
        save_btn.clicked.connect(self._on_save)
        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet(secondary_button_style(settings.dark_mode))
        close_btn.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(close_btn)
        buttons.addWidget(save_btn)

        root = QVBoxLayout(self)
        self._secret_warning = QLabel(
            "Warning: DPAPI encryption was unavailable; API keys were stored marked 'plain:'. "
            "Protect access to %APPDATA%\\Tufan.",
            self,
        )
        self._secret_warning.setWordWrap(True)
        warn_bg = "#4A2218" if settings.dark_mode else "#FDE8E4"
        warn_fg = "#FFDAD4" if settings.dark_mode else "#8C1D18"
        self._secret_warning.setStyleSheet(
            f"color: {warn_fg}; background: {warn_bg}; border-radius: 6px; padding: 8px;"
        )
        self._secret_warning.setVisible(storage.has_unprotected_secrets())
        root.addWidget(self._secret_warning)
        root.addWidget(tabs, 1)
        root.addLayout(buttons)

        self._load_values(settings)
        self._refresh_reminders()

    def open_reminders_tab(self) -> None:
        self._tabs.setCurrentIndex(3)

    def _build_general_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setVerticalSpacing(12)

        intro = QLabel(
            "Character: <b>Bangladeshi Deshi Rooster (দেশি মোরগ)</b><br>"
            "Tip: drop a transparent PNG named <code>rooster-photo.png</code> into "
            "<code>%APPDATA%\\Tufan\\</code> to use your own real photo.",
            tab,
        )
        intro.setWordWrap(True)
        form.addRow(intro)

        self._lang = QComboBox(tab)
        self._lang.addItem("English + Bangla", "both")
        self._lang.addItem("English only", "en")
        self._lang.addItem("Bangla only (বাংলা)", "bn")
        form.addRow("Language:", self._lang)

        self._size_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._size_slider.setRange(60, 180)
        self._size_label = QLabel("100%", tab)
        self._size_slider.valueChanged.connect(lambda v: self._size_label.setText(f"{v}%"))
        size_row = QHBoxLayout()
        size_row.addWidget(self._size_slider)
        size_row.addWidget(self._size_label)
        form.addRow("Rooster size:", size_row)

        self._bubble_size_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._bubble_size_slider.setRange(8, 18)
        self._bubble_size_label = QLabel("10 pt", tab)
        self._bubble_size_slider.valueChanged.connect(lambda v: self._bubble_size_label.setText(f"{v} pt"))
        bs_row = QHBoxLayout()
        bs_row.addWidget(self._bubble_size_slider)
        bs_row.addWidget(self._bubble_size_label)
        form.addRow("Bubble text size:", bs_row)

        self._dark_mode = QCheckBox("Dark mode", tab)
        self._reduced_motion = QCheckBox("Reduced motion (calmer animations)", tab)
        self._festivals = QCheckBox("Festival greetings (New Year, Pohela Boishakh, Eid)", tab)
        self._start_with_win = QCheckBox("Start with Windows", tab)
        form.addRow(self._dark_mode)
        form.addRow(self._reduced_motion)
        form.addRow(self._festivals)
        form.addRow(self._start_with_win)

        self._eid_date = QLineEdit(tab)
        self._eid_date.setPlaceholderText("YYYY-MM-DD (optional)")
        form.addRow("Eid date:", self._eid_date)

        self._briefing_mode = QComboBox(tab)
        self._briefing_mode.addItem("Off (default)", "off")
        self._briefing_mode.addItem("One-time next startup", "once")
        self._briefing_mode.addItem("Every sign-in / launch", "always")
        form.addRow("Startup briefing:", self._briefing_mode)

        self._briefing_toast = QCheckBox(
            "Also show Windows toast notification for startup briefing", tab
        )
        form.addRow(self._briefing_toast)

        guide_btn = QPushButton("View Quick Guide", tab)
        guide_btn.setStyleSheet(secondary_button_style(self._settings.dark_mode))
        guide_btn.clicked.connect(self.guide_requested.emit)
        reset_btn = QPushButton("Reset Settings...", tab)
        reset_btn.setStyleSheet(danger_button_style())
        reset_btn.clicked.connect(self._on_reset_settings)
        util_row = QHBoxLayout()
        util_row.addWidget(guide_btn)
        util_row.addWidget(reset_btn)
        form.addRow("Help / Reset:", util_row)
        return tab

    def _build_sound_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setVerticalSpacing(12)

        sounds_dir = resolve_rooster_sounds_dir()
        self._sound_mgr = RoosterSoundManager(sounds_dir)
        mgr = self._sound_mgr
        crow_n = len(mgr.list_clips("crow"))
        cluck_n = len(mgr.list_clips("cluck"))
        alarm_n = len(mgr.list_clips("alarm"))

        byo_note = (
            " (folder currently empty — add real WAV files or restore the bundled starter clips)"
            if (crow_n + cluck_n + alarm_n) == 0
            else ""
        )
        status_msg = (
            f"<b>Real Rooster WAVs found:</b> {crow_n} crow, {cluck_n} cluck, {alarm_n} alarm{byo_note}.<br>"
            "No synthetic, AI, or cartoon sounds are ever used. "
            "Replace or add your own <code>crow_1..5.wav</code>, <code>cluck_1..2.wav</code>, and <code>alarm_1..2.wav</code> "
            f"into:<br><code>{sounds_dir}</code>"
        )
        status_lbl = QLabel(status_msg, tab)
        status_lbl.setWordWrap(True)
        bg = "#382F29" if self._settings.dark_mode else "#FDF0DF"
        fg = "#FFE6C4" if self._settings.dark_mode else "#6B442A"
        status_lbl.setStyleSheet(f"color: {fg}; background: {bg}; border-radius: 6px; padding: 8px;")
        form.addRow(status_lbl)

        btn_row = QHBoxLayout()
        self._test_sound_btn = QPushButton("Test sound", tab)
        self._test_sound_btn.clicked.connect(self._on_test_sound)
        open_btn = QPushButton("Open rooster-sounds Folder", tab)
        open_btn.setStyleSheet(secondary_button_style(self._settings.dark_mode))
        open_btn.clicked.connect(lambda: (sounds_dir.mkdir(parents=True, exist_ok=True), QDesktopServices.openUrl(QUrl.fromLocalFile(str(sounds_dir)))))
        btn_row.addWidget(self._test_sound_btn)
        btn_row.addWidget(open_btn)
        form.addRow(btn_row)

        self._test_sound_status = QLabel("", tab)
        self._test_sound_status.setWordWrap(True)
        form.addRow(self._test_sound_status)

        self._voice_muted = QCheckBox("Mute all audio (show text bubbles only)", tab)
        form.addRow(self._voice_muted)

        self._volume_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._volume_slider.setRange(0, 100)
        self._volume_label = QLabel("90%", tab)
        self._volume_slider.valueChanged.connect(lambda v: self._volume_label.setText(f"{v}%"))
        vol_row = QHBoxLayout()
        vol_row.addWidget(self._volume_slider)
        vol_row.addWidget(self._volume_label)
        form.addRow("Volume:", vol_row)

        # Kept for compatibility/advanced TTS settings
        self._voice_enabled = QCheckBox("Allow fallback voice settings (not used in rooster mode)", tab)
        self._en_voice = QCheckBox("English SAPI voice", tab)
        self._bn_voice = QCheckBox("Bangla Azure voice (bn-BD-PradeepNeural)", tab)
        self._rate_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._rate_slider.setRange(-5, 5)
        self._pitch_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._pitch_slider.setRange(-5, 5)
        self._azure_key = QLineEdit(tab)
        self._azure_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._azure_key.setPlaceholderText("Optional Azure Speech key (DPAPI-encrypted)")
        self._azure_region = QLineEdit(tab)
        self._azure_region.setPlaceholderText("e.g. southeastasia")
        form.addRow(self._voice_enabled)
        form.addRow(self._en_voice)
        form.addRow(self._bn_voice)
        form.addRow("Voice speed:", self._rate_slider)
        form.addRow("Voice pitch:", self._pitch_slider)
        form.addRow("Azure Key:", self._azure_key)
        form.addRow("Azure Region:", self._azure_region)
        return tab

    def _build_timers_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setVerticalSpacing(10)

        self._focus_min = QSpinBox(tab)
        self._focus_min.setRange(1, 180)
        form.addRow("Focus duration (min):", self._focus_min)

        self._break_min = QSpinBox(tab)
        self._break_min.setRange(1, 60)
        form.addRow("Break duration (min):", self._break_min)

        self._focus_quiet = QCheckBox("Quiet mode during focus (suppress app comments)", tab)
        form.addRow(self._focus_quiet)

        self._water_enabled = QCheckBox("Water alert every (min):", tab)
        self._water_min = QSpinBox(tab)
        self._water_min.setRange(5, 240)
        form.addRow(self._water_enabled, self._water_min)

        self._eye_enabled = QCheckBox("Eye break every (min):", tab)
        self._eye_min = QSpinBox(tab)
        self._eye_min.setRange(5, 180)
        form.addRow(self._eye_enabled, self._eye_min)

        self._posture_enabled = QCheckBox("Posture break every (min):", tab)
        self._posture_min = QSpinBox(tab)
        self._posture_min.setRange(5, 240)
        form.addRow(self._posture_enabled, self._posture_min)

        self._bat_low = QSpinBox(tab)
        self._bat_low.setRange(5, 50)
        form.addRow("Low battery alert (%):", self._bat_low)

        self._bat_full = QSpinBox(tab)
        self._bat_full.setRange(80, 100)
        form.addRow("Full battery alert (%):", self._bat_full)

        self._app_comments = QCheckBox("Comment on active app category", tab)
        form.addRow(self._app_comments)

        self._app_cooldown = QSpinBox(tab)
        self._app_cooldown.setRange(1, 120)
        form.addRow("App comment cooldown (min):", self._app_cooldown)

        self._ignored_apps = QLineEdit(tab)
        self._ignored_apps.setPlaceholderText("e.g. notepad.exe, calc.exe")
        form.addRow("Ignored apps:", self._ignored_apps)

        self._todo_nudges = QCheckBox("Gentle to-do nudges every (min):", tab)
        self._todo_nudge_min = QSpinBox(tab)
        self._todo_nudge_min.setRange(5, 240)
        form.addRow(self._todo_nudges, self._todo_nudge_min)

        self._dnd_enabled = QCheckBox("Do Not Disturb (no sound/popups; holds reminders)", tab)
        form.addRow(self._dnd_enabled)

        self._dnd_sched = QCheckBox("Quiet hours (HH:MM):", tab)
        self._dnd_start = QLineEdit(tab)
        self._dnd_start.setMaximumWidth(64)
        self._dnd_start.setPlaceholderText("22:00")
        self._dnd_end = QLineEdit(tab)
        self._dnd_end.setMaximumWidth(64)
        self._dnd_end.setPlaceholderText("07:00")
        dnd_row = QHBoxLayout()
        dnd_row.addWidget(self._dnd_start)
        dnd_row.addWidget(QLabel("to", tab))
        dnd_row.addWidget(self._dnd_end)
        dnd_row.addStretch()
        form.addRow(self._dnd_sched, dnd_row)

        self._summary_enabled = QCheckBox("Daily summary at (HH:MM):", tab)
        self._summary_time = QLineEdit(tab)
        self._summary_time.setMaximumWidth(64)
        self._summary_time.setPlaceholderText("20:00")
        form.addRow(self._summary_enabled, self._summary_time)

        self._hotkey_enabled = QCheckBox("Show/hide shortcut:", tab)
        self._hotkey_combo = QLineEdit(tab)
        self._hotkey_combo.setMaximumWidth(120)
        self._hotkey_combo.setPlaceholderText("Ctrl+Alt+T")
        form.addRow(self._hotkey_enabled, self._hotkey_combo)

        self._study_silence_health = QCheckBox(
            "Silence water/eye/posture and stare alerts during Study Mode", tab
        )
        form.addRow(self._study_silence_health)

        self._reels_enabled = QCheckBox("Daily Instagram Reels counter (manual + hotkey)", tab)
        self._reels_limit = QSpinBox(tab)
        self._reels_limit.setRange(0, 500)
        self._reels_limit.setSpecialValueText("No limit")
        form.addRow(self._reels_enabled, self._reels_limit)

        self._reels_hotkey_enabled = QCheckBox("Quick +1 Reel shortcut:", tab)
        self._reels_hotkey_combo = QLineEdit(tab)
        self._reels_hotkey_combo.setMaximumWidth(120)
        self._reels_hotkey_combo.setPlaceholderText("Ctrl+Alt+R")
        form.addRow(self._reels_hotkey_enabled, self._reels_hotkey_combo)

        cv_ready = is_opencv_available()
        label_txt = (
            "Screen-staring reminder (local webcam + mouse/keyboard fallback; 20 s away resets)"
            if cv_ready
            else "Screen-staring reminder (estimates from mouse/keyboard activity; no camera)"
        )
        self._eye_tracking_enabled = QCheckBox(label_txt, tab)
        self._eye_tracking_enabled.toggled.connect(self._on_eye_tracking_toggled)
        self._eye_stare_sec = QSpinBox(tab)
        self._eye_stare_sec.setRange(15, 10800)
        self._eye_stare_sec.setSuffix(" s")
        form.addRow(self._eye_tracking_enabled, self._eye_stare_sec)

        self._camera_mode_status = QCheckBox(
            "Camera mode: Available locally (consent required)"
            if cv_ready
            else "Camera mode: Disabled (OpenCV not included in this build)",
            tab,
        )
        self._camera_mode_status.setEnabled(False)
        self._camera_mode_status.setChecked(False)
        form.addRow(self._camera_mode_status)

        eye_status_text = (
            "Webcam frames stay 100% local (no images saved/uploaded). Note: glasses or dim lighting can reduce accuracy; full-screen video does not reset the timer."
            if cv_ready
            else "Without a camera, Tufan estimates screen time from mouse and keyboard activity (never logs keys). Watching full-screen video/presentation does not reset the timer."
        )
        self._eye_tracking_note = QLabel(eye_status_text, tab)
        self._eye_tracking_note.setWordWrap(True)
        form.addRow(self._eye_tracking_note)
        return tab

    def _build_reminders_tab(self) -> QWidget:
        tab = QWidget(self)
        layout = QVBoxLayout(tab)

        self._reminder_text = QLineEdit(tab)
        self._reminder_text.setPlaceholderText("Reminder text...")
        self._reminder_due = QDateTimeEdit(tab)
        self._reminder_due.setCalendarPopup(True)
        default_due = datetime.now() + timedelta(minutes=30)
        self._reminder_due.setDateTime(
            QDateTime(default_due.year, default_due.month, default_due.day, default_due.hour, default_due.minute, 0)
        )

        self._reminder_recurrence = QComboBox(tab)
        self._reminder_recurrence.addItem("One-time", "once")
        self._reminder_recurrence.addItem("Daily", "daily")
        self._reminder_recurrence.addItem("Weekly", "weekly")

        self._day_checks: dict[str, QCheckBox] = {}
        days_row = QHBoxLayout()
        for name in WEEKDAY_NAMES:
            cb = QCheckBox(name.capitalize(), tab)
            self._day_checks[name] = cb
            days_row.addWidget(cb)

        add_btn = QPushButton("Add Reminder", tab)
        add_btn.clicked.connect(self._on_add_reminder)

        row = QHBoxLayout()
        row.addWidget(self._reminder_due)
        row.addWidget(self._reminder_recurrence)
        row.addWidget(add_btn)

        self._reminder_list = QListWidget(tab)
        del_btn = QPushButton("Delete Selected", tab)
        del_btn.setStyleSheet(danger_button_style())
        del_btn.clicked.connect(self._on_delete_reminder)

        layout.addWidget(self._reminder_text)
        layout.addLayout(row)
        layout.addLayout(days_row)
        layout.addWidget(self._reminder_list)
        layout.addWidget(del_btn)
        return tab

    def _build_extras_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setVerticalSpacing(10)

        self._click_through = QCheckBox("Click-through mode (reversible from tray)", tab)
        self._window_walking = QCheckBox("Walk on window tops (geometry only)", tab)
        self._edge_climb = QCheckBox("Climb screen edges", tab)
        self._second_pet = QCheckBox("Show a second rooster friend", tab)
        form.addRow(self._click_through)
        form.addRow(self._window_walking)
        form.addRow(self._edge_climb)
        form.addRow(self._second_pet)

        backup_btn = QPushButton("Export Backup...", tab)
        backup_btn.setStyleSheet(secondary_button_style(self._settings.dark_mode))
        backup_btn.clicked.connect(self._on_export_backup)
        restore_btn = QPushButton("Restore Backup...", tab)
        restore_btn.setStyleSheet(secondary_button_style(self._settings.dark_mode))
        restore_btn.clicked.connect(self._on_restore_backup)
        br_row = QHBoxLayout()
        br_row.addWidget(backup_btn)
        br_row.addWidget(restore_btn)
        form.addRow("Backup (no API keys):", br_row)

        self._update_check = QCheckBox("Check for updates at startup (never auto-installs)", tab)
        form.addRow(self._update_check)

        self._update_manifest_url = QLineEdit(tab)
        self._update_manifest_url.setPlaceholderText("Optional public https://.../version.json")
        form.addRow("Manifest URL:", self._update_manifest_url)

        self._update_token = QLineEdit(tab)
        self._update_token.setEchoMode(QLineEdit.EchoMode.Password)
        self._update_token.setPlaceholderText("Optional read-only GitHub token (private repo)")
        form.addRow("GitHub Token:", self._update_token)

        check_btn = QPushButton("Check for Updates Now", tab)
        check_btn.setStyleSheet(secondary_button_style(self._settings.dark_mode))
        check_btn.clicked.connect(lambda: self.check_updates_requested.emit(self._collect_settings()))
        form.addRow(check_btn)

        self._ai_enabled = QCheckBox("Enable AI Chat && Push-to-Talk (Gemini API, off by default)", tab)
        form.addRow(self._ai_enabled)

        self._gemini_key = QLineEdit(tab)
        self._gemini_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._gemini_key.setPlaceholderText("Your own Gemini API key (DPAPI-encrypted)")
        form.addRow("Gemini API Key:", self._gemini_key)

        self._gemini_model = QComboBox(tab)
        for mid, label in SUPPORTED_MODELS:
            self._gemini_model.addItem(label, mid)
        form.addRow("Gemini Model:", self._gemini_model)

        note = QLabel(
            "Privacy: No keylogging or screenshots. Only the active app's process name is read locally. "
            "All API keys stay DPAPI-encrypted on your PC and are excluded from backups.",
            tab,
        )
        note.setWordWrap(True)
        bg = "#382F29" if self._settings.dark_mode else "#FDF0DF"
        fg = "#FFE6C4" if self._settings.dark_mode else "#6B442A"
        note.setStyleSheet(f"color: {fg}; background: {bg}; border-radius: 6px; padding: 8px;")
        form.addRow(note)
        return tab

    def _load_values(self, s: AppSettings) -> None:
        self._lang.setCurrentIndex(max(0, self._lang.findData(s.language)))
        self._size_slider.setValue(max(60, min(180, s.pet_scale)))
        self._bubble_size_slider.setValue(max(8, min(18, s.bubble_font_size)))
        self._dark_mode.setChecked(s.dark_mode)
        self._reduced_motion.setChecked(s.reduced_motion)
        self._festivals.setChecked(s.festivals_enabled)
        self._eid_date.setText(s.eid_date)
        self._briefing_mode.setCurrentIndex(max(0, self._briefing_mode.findData(s.startup_briefing_mode)))
        self._briefing_toast.setChecked(s.startup_briefing_toast)
        self._start_with_win.setChecked(s.start_with_windows)

        self._voice_muted.setChecked(s.voice_muted)
        self._volume_slider.setValue(max(0, min(100, s.voice_volume)))
        self._voice_enabled.setChecked(s.voice_enabled)
        self._en_voice.setChecked(s.english_voice_enabled)
        self._bn_voice.setChecked(s.bangla_voice_enabled)
        self._rate_slider.setValue(max(-5, min(5, s.voice_rate)))
        self._pitch_slider.setValue(max(-5, min(5, s.voice_pitch)))
        self._azure_key.setText(s.azure_speech_key)
        self._azure_region.setText(s.azure_speech_region)

        self._focus_min.setValue(s.focus_minutes)
        self._break_min.setValue(s.break_minutes)
        self._focus_quiet.setChecked(s.focus_quiet_mode)
        self._water_enabled.setChecked(s.water_enabled)
        self._water_min.setValue(s.water_interval_minutes)
        self._eye_enabled.setChecked(s.eye_break_enabled)
        self._eye_min.setValue(s.eye_break_minutes)
        self._posture_enabled.setChecked(s.posture_break_enabled)
        self._posture_min.setValue(s.posture_break_minutes)
        self._bat_low.setValue(s.battery_low_percent)
        self._bat_full.setValue(s.battery_full_percent)
        self._app_comments.setChecked(s.app_comments_enabled)
        self._app_cooldown.setValue(s.app_comment_cooldown_minutes)
        self._ignored_apps.setText(s.ignored_apps)
        self._todo_nudges.setChecked(s.todo_nudges_enabled)
        self._todo_nudge_min.setValue(s.todo_nudge_minutes)
        self._dnd_enabled.setChecked(s.dnd_enabled)
        self._dnd_sched.setChecked(s.dnd_schedule_enabled)
        self._dnd_start.setText(s.dnd_start_hhmm)
        self._dnd_end.setText(s.dnd_end_hhmm)
        self._summary_enabled.setChecked(s.daily_summary_enabled)
        self._summary_time.setText(s.daily_summary_time)
        self._hotkey_enabled.setChecked(s.hotkey_enabled)
        self._hotkey_combo.setText(s.hotkey_combo)
        self._study_silence_health.setChecked(s.study_silence_health_breaks)
        self._reels_enabled.setChecked(s.reels_counter_enabled)
        self._reels_limit.setValue(max(0, min(500, s.reels_daily_limit)))
        self._reels_hotkey_enabled.setChecked(s.reels_hotkey_enabled)
        self._reels_hotkey_combo.setText(s.reels_hotkey_combo)
        self._eye_tracking_enabled.blockSignals(True)
        self._eye_tracking_enabled.setChecked(s.eye_tracking_enabled)
        self._eye_tracking_enabled.blockSignals(False)
        self._eye_stare_sec.setValue(max(15, min(10800, s.eye_stare_seconds)))

        self._click_through.setChecked(s.click_through)
        self._window_walking.setChecked(s.window_walking_enabled)
        self._edge_climb.setChecked(s.edge_climb_enabled)
        self._second_pet.setChecked(s.second_pet_enabled)
        self._update_check.setChecked(s.update_check_enabled)
        self._update_manifest_url.setText(s.update_manifest_url)
        self._update_token.setText(s.update_github_token)
        self._ai_enabled.setChecked(s.ai_chat_enabled)
        self._gemini_key.setText(s.gemini_api_key)
        self._gemini_model.setCurrentIndex(max(0, self._gemini_model.findData(s.gemini_model)))

    def _collect_settings(self) -> AppSettings:
        return replace(
            self._settings,
            skin="deshi_rooster",
            language=str(self._lang.currentData()),
            pet_scale=self._size_slider.value(),
            bubble_font_size=self._bubble_size_slider.value(),
            dark_mode=self._dark_mode.isChecked(),
            reduced_motion=self._reduced_motion.isChecked(),
            festivals_enabled=self._festivals.isChecked(),
            eid_date=self._eid_date.text().strip(),
            startup_briefing_mode=str(self._briefing_mode.currentData() or "off"),
            startup_briefing_toast=self._briefing_toast.isChecked(),
            start_with_windows=self._start_with_win.isChecked(),
            voice_muted=self._voice_muted.isChecked(),
            voice_volume=self._volume_slider.value(),
            voice_enabled=self._voice_enabled.isChecked(),
            english_voice_enabled=self._en_voice.isChecked(),
            bangla_voice_enabled=self._bn_voice.isChecked(),
            voice_rate=self._rate_slider.value(),
            voice_pitch=self._pitch_slider.value(),
            azure_speech_key=self._azure_key.text().strip(),
            azure_speech_region=self._azure_region.text().strip().lower(),
            focus_minutes=self._focus_min.value(),
            break_minutes=self._break_min.value(),
            focus_quiet_mode=self._focus_quiet.isChecked(),
            water_enabled=self._water_enabled.isChecked(),
            water_interval_minutes=self._water_min.value(),
            eye_break_enabled=self._eye_enabled.isChecked(),
            eye_break_minutes=self._eye_min.value(),
            posture_break_enabled=self._posture_enabled.isChecked(),
            posture_break_minutes=self._posture_min.value(),
            battery_low_percent=self._bat_low.value(),
            battery_full_percent=self._bat_full.value(),
            app_comment_cooldown_minutes=self._app_cooldown.value(),
            app_comments_enabled=self._app_comments.isChecked(),
            ignored_apps=self._ignored_apps.text().strip(),
            todo_nudges_enabled=self._todo_nudges.isChecked(),
            todo_nudge_minutes=self._todo_nudge_min.value(),
            dnd_enabled=self._dnd_enabled.isChecked(),
            dnd_schedule_enabled=self._dnd_sched.isChecked(),
            dnd_start_hhmm=self._dnd_start.text().strip() or "22:00",
            dnd_end_hhmm=self._dnd_end.text().strip() or "07:00",
            daily_summary_enabled=self._summary_enabled.isChecked(),
            daily_summary_time=self._summary_time.text().strip() or "20:00",
            hotkey_enabled=self._hotkey_enabled.isChecked(),
            hotkey_combo=self._hotkey_combo.text().strip() or "Ctrl+Alt+T",
            study_silence_health_breaks=self._study_silence_health.isChecked(),
            reels_counter_enabled=self._reels_enabled.isChecked(),
            reels_daily_limit=self._reels_limit.value(),
            reels_hotkey_enabled=self._reels_hotkey_enabled.isChecked(),
            reels_hotkey_combo=self._reels_hotkey_combo.text().strip() or "Ctrl+Alt+R",
            eye_tracking_enabled=self._eye_tracking_enabled.isChecked(),
            eye_stare_seconds=self._eye_stare_sec.value(),
            click_through=self._click_through.isChecked(),
            window_walking_enabled=self._window_walking.isChecked(),
            edge_climb_enabled=self._edge_climb.isChecked(),
            second_pet_enabled=self._second_pet.isChecked(),
            update_check_enabled=self._update_check.isChecked(),
            update_manifest_url=self._update_manifest_url.text().strip(),
            update_github_token=self._update_token.text().strip(),
            ai_chat_enabled=self._ai_enabled.isChecked(),
            gemini_api_key=self._gemini_key.text().strip(),
            gemini_model=str(self._gemini_model.currentData()),
        )

    def _on_eye_tracking_toggled(self, checked: bool) -> None:
        if not checked:
            return
        if is_opencv_available():
            msg = (
                "Local webcam screen-staring detection is 100% local.\n\n"
                "• Frames are checked in memory only — no images or video are ever saved or sent online.\n"
                "• A red CAM ON indicator lets you turn it off in one click.\n"
                "• Glasses or low light may reduce accuracy.\n"
                "• Without a camera, Tufan estimates from mouse/keyboard activity (never logs keys).\n\n"
                "Enable screen-staring detection?"
            )
            title = "Enable Camera Screen-Staring Detection?"
        else:
            msg = (
                "Camera mode is disabled because OpenCV is not included in this build.\n\n"
                "Tufan will estimate screen time from mouse and keyboard activity only (never logs keys). "
                "Full-screen video or presentation playback does not reset the timer.\n\n"
                "Enable screen-staring reminder?"
            )
            title = "Enable Screen-Staring Reminder?"
        ans = QMessageBox.question(
            self,
            title,
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            self._eye_tracking_enabled.blockSignals(True)
            self._eye_tracking_enabled.setChecked(False)
            self._eye_tracking_enabled.blockSignals(False)

    def _on_test_sound(self) -> None:
        from tufan.features.dnd import is_dnd_active

        vol = self._volume_slider.value()
        muted = self._voice_muted.isChecked()
        self.test_sound_requested.emit(vol, muted)
        if is_dnd_active(self._collect_settings()):
            self._test_sound_status.setText("Do Not Disturb is active — sound suppressed.")
            return
        if muted or vol <= 0:
            self._test_sound_status.setText("Muted (or volume 0%) — sound suppressed.")
            return
        clip = self._sound_mgr.pick_clip("crow", time.monotonic(), force=True)
        if clip is None:
            self._test_sound_status.setText("No crow WAV found in rooster-sounds/.")
            return
        ok = self._sound_mgr.play_async(clip, muted=False, volume=vol)
        self._test_sound_status.setText(
            f"Playing {clip.name} at {vol}%." if ok else f"Could not play {clip.name} on this platform."
        )

    def _on_save(self) -> None:
        updated = self._collect_settings()
        self._storage.save_settings(updated)
        self._secret_warning.setVisible(self._storage.has_unprotected_secrets())
        self._settings = updated
        self.settings_saved.emit(updated)
        self.accept()

    def _refresh_reminders(self) -> None:
        self._reminder_list.clear()
        for r in self._storage.list_reminders(include_completed=False):
            if r.recurrence == "daily":
                tag = " [Daily]"
            elif r.recurrence == "weekly":
                tag = f" [Weekly: {r.weekly_days}]" if r.weekly_days else " [Weekly]"
            else:
                tag = ""
            item = QListWidgetItem(f"[{r.due_at.replace('T', ' ')}]{tag} {r.text}")
            item.setData(1, r.id)
            self._reminder_list.addItem(item)

    def _on_add_reminder(self) -> None:
        text = self._reminder_text.text().strip()
        if not text:
            return
        due_py = self._reminder_due.dateTime().toPython()
        recurrence = str(self._reminder_recurrence.currentData())
        weekly_days = ",".join(
            name for name, cb in self._day_checks.items() if cb.isChecked()
        )
        if recurrence == "weekly" and not parse_weekly_days(weekly_days):
            weekly_days = WEEKDAY_NAMES[due_py.weekday()]
        self._storage.add_reminder(text, due_py, recurrence=recurrence, weekly_days=weekly_days)
        self._reminder_text.clear()
        self._refresh_reminders()

    def _on_delete_reminder(self) -> None:
        item = self._reminder_list.currentItem()
        if item is None:
            return
        rid = item.data(1)
        if isinstance(rid, int):
            self._storage.delete_reminder(rid)
            self._refresh_reminders()

    def _on_export_backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Tufan Backup", "tufan_backup.json", "JSON Files (*.json)"
        )
        if not path:
            return
        try:
            export_backup(self._storage, path)
            QMessageBox.information(
                self, "Backup Saved", f"Backup saved (API keys excluded):\n{path}"
            )
        except Exception as exc:
            QMessageBox.warning(self, "Backup Failed", str(exc))

    def _on_restore_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Restore Tufan Backup", "", "JSON Files (*.json)"
        )
        if not path:
            return
        try:
            safety = restore_backup(self._storage, path)
        except BackupError as exc:
            QMessageBox.warning(self, "Restore Failed", str(exc))
            return
        refreshed = self._storage.load_settings()
        self._settings = refreshed
        self._load_values(refreshed)
        self._refresh_reminders()
        self.backup_restored.emit()
        QMessageBox.information(
            self,
            "Restore Complete",
            f"Data restored (your API keys were preserved).\nPrevious data auto-saved to:\n{safety}",
        )

    def _on_reset_settings(self) -> None:
        answer = QMessageBox.question(
            self,
            "Reset Settings",
            "Reset all settings back to defaults?\n\n"
            "Your reminders, tasks, deadlines, and focus history will be kept.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        defaults = self._storage.reset_settings_keep_data(keep_first_run_done=True)
        defaults.is_upset = self._settings.is_upset
        self._storage.save_settings(defaults)
        self._settings = defaults
        self._load_values(defaults)
        self.settings_saved.emit(defaults)
        QMessageBox.information(
            self,
            "Settings Reset",
            "Settings were reset to defaults. Your reminders, tasks, deadlines, and statistics were kept.",
        )
