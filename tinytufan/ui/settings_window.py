"""Warm-styled Settings and Reminders window for TinyTufan."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

from PySide6.QtCore import QDateTime, Qt, Signal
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
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from tinytufan.features.ai_chat import SUPPORTED_MODELS
from tinytufan.pet.outfits import OUTFITS
from tinytufan.pet.skins import SKINS
from tinytufan.storage.backup import BackupError, export_backup, restore_backup
from tinytufan.storage.database import WEEKDAY_NAMES, AppSettings, Storage, parse_weekly_days
from tinytufan.ui.speech_bubble import choose_bilingual_font
from tinytufan.ui.theme import danger_button_style, dialog_stylesheet, secondary_button_style


class SettingsWindow(QDialog):
    """Configures TinyTufan preferences, privacy-disclosed Azure Bangla voice, and reminders."""

    settings_saved = Signal(AppSettings)
    test_voice_requested = Signal(str, AppSettings)  # "en" or "bn"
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

        self.setWindowTitle("TinyTufan Settings")
        self.setMinimumWidth(440)
        self.setStyleSheet(dialog_stylesheet(settings.dark_mode))
        font = choose_bilingual_font(9)
        self.setFont(font)

        tabs = QTabWidget(self)
        self._tabs = tabs
        tabs.addTab(self._build_general_tab(), "General & Voice")
        tabs.addTab(self._build_timers_tab(), "Timers & Alerts")
        tabs.addTab(self._build_reminders_tab(), "Reminders")
        tabs.addTab(self._build_updates_tab(), "Extras && AI")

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
        root.addWidget(tabs)
        root.addLayout(buttons)

        self._load_values(settings)
        self._refresh_reminders()

    def open_reminders_tab(self) -> None:
        self._tabs.setCurrentIndex(2)

    def _build_general_tab(self) -> QWidget:
        tab = QWidget(self)
        form = QFormLayout(tab)

        self._lang = QComboBox(tab)
        self._lang.addItem("English + Bangla", "both")
        self._lang.addItem("English only", "en")
        self._lang.addItem("Bangla only (বাংলা)", "bn")
        form.addRow("Language:", self._lang)

        self._voice_enabled = QCheckBox("Enable voice", tab)
        self._voice_muted = QCheckBox("Mute audio (show bubbles only)", tab)
        self._volume_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._volume_slider.setRange(0, 100)
        self._volume_label = QLabel("90%", tab)
        self._volume_slider.valueChanged.connect(lambda v: self._volume_label.setText(f"{v}%"))
        vol_row = QHBoxLayout()
        vol_row.addWidget(self._volume_slider)
        vol_row.addWidget(self._volume_label)

        self._en_voice = QCheckBox("English offline male voice (Windows SAPI)", tab)
        self._bn_voice = QCheckBox("Bangla online voice (Azure bn-BD-PradeepNeural)", tab)
        form.addRow(self._voice_enabled)
        form.addRow(self._voice_muted)
        form.addRow("Volume:", vol_row)

        self._rate_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._rate_slider.setRange(-5, 5)
        self._rate_label = QLabel("-1", tab)
        self._rate_slider.valueChanged.connect(lambda v: self._rate_label.setText(f"{v:+d}"))
        rate_row = QHBoxLayout()
        rate_row.addWidget(self._rate_slider)
        rate_row.addWidget(self._rate_label)
        form.addRow("Speed:", rate_row)

        self._pitch_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._pitch_slider.setRange(-5, 5)
        self._pitch_label = QLabel("0", tab)
        self._pitch_slider.valueChanged.connect(lambda v: self._pitch_label.setText(f"{v:+d}"))
        pitch_row = QHBoxLayout()
        pitch_row.addWidget(self._pitch_slider)
        pitch_row.addWidget(self._pitch_label)
        form.addRow("Pitch:", pitch_row)

        test_en = QPushButton("Test English", tab)
        test_en.clicked.connect(lambda: self.test_voice_requested.emit("en", self._collect_settings()))
        test_bn = QPushButton("Test Bangla", tab)
        test_bn.clicked.connect(lambda: self.test_voice_requested.emit("bn", self._collect_settings()))
        test_row = QHBoxLayout()
        test_row.addWidget(test_en)
        test_row.addWidget(test_bn)
        form.addRow("Preview:", test_row)

        form.addRow(self._en_voice)
        form.addRow(self._bn_voice)

        self._azure_key = QLineEdit(tab)
        self._azure_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._azure_key.setPlaceholderText("Enter your own Azure Speech key")
        form.addRow("Azure Speech Key:", self._azure_key)

        self._azure_region = QLineEdit(tab)
        self._azure_region.setPlaceholderText("e.g. southeastasia")
        form.addRow("Azure Region:", self._azure_region)

        self._size_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._size_slider.setRange(60, 180)
        self._size_label = QLabel("100%", tab)
        self._size_slider.valueChanged.connect(lambda v: self._size_label.setText(f"{v}%"))
        size_row = QHBoxLayout()
        size_row.addWidget(self._size_slider)
        size_row.addWidget(self._size_label)
        form.addRow("Size:", size_row)

        self._bubble_size_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._bubble_size_slider.setRange(8, 18)
        self._bubble_size_label = QLabel("10 pt", tab)
        self._bubble_size_slider.valueChanged.connect(lambda v: self._bubble_size_label.setText(f"{v} pt"))
        bs_row = QHBoxLayout()
        bs_row.addWidget(self._bubble_size_slider)
        bs_row.addWidget(self._bubble_size_label)
        form.addRow("Bubble text size:", bs_row)

        self._skin = QComboBox(tab)
        for skin_id, skin in SKINS.items():
            self._skin.addItem(skin.name, skin_id)
        self._skin.addItem("Deshi Rooster (দেশি মোরগ)", "deshi_rooster")
        form.addRow("Skin:", self._skin)

        self._outfit = QComboBox(tab)
        for oid, olabel in OUTFITS.items():
            self._outfit.addItem(olabel, oid)
        form.addRow("Outfit:", self._outfit)

        self._festivals = QCheckBox("Festival greetings (New Year, Pohela Boishakh, Eid)", tab)
        form.addRow(self._festivals)

        self._eid_date = QLineEdit(tab)
        self._eid_date.setPlaceholderText("YYYY-MM-DD (optional)")
        form.addRow("Eid date:", self._eid_date)

        self._click_through = QCheckBox("Click-through mode (turn off anytime from tray)", tab)
        self._window_walking = QCheckBox("Walk on window tops (geometry only, no titles)", tab)
        self._edge_climb = QCheckBox("Climb screen edges", tab)
        form.addRow(self._click_through)
        form.addRow(self._window_walking)
        form.addRow(self._edge_climb)

        self._dark_mode = QCheckBox("Dark mode", tab)
        form.addRow(self._dark_mode)

        self._reduced_motion = QCheckBox("Reduced motion (calmer animations)", tab)
        form.addRow(self._reduced_motion)

        guide_btn = QPushButton("View First-Run Guide", tab)
        guide_btn.setStyleSheet(secondary_button_style(self._settings.dark_mode))
        guide_btn.clicked.connect(self.guide_requested.emit)
        reset_btn = QPushButton("Reset Settings...", tab)
        reset_btn.setStyleSheet(danger_button_style())
        reset_btn.clicked.connect(self._on_reset_settings)
        util_row = QHBoxLayout()
        util_row.addWidget(guide_btn)
        util_row.addWidget(reset_btn)
        form.addRow("Help / Reset:", util_row)

        self._start_with_win = QCheckBox("Start TinyTufan with Windows", tab)
        form.addRow(self._start_with_win)

        privacy_note = QLabel(
            "Privacy: No keylogging or screenshots. Only the active app's process name "
            "is read locally. The only network use is Bangla speech, which sends only "
            "the text to be spoken—never app or file names.",
            tab,
        )
        privacy_note.setWordWrap(True)
        privacy_note.setStyleSheet("color: #6B442A; background: #FDF0DF; border-radius: 6px; padding: 6px;")
        form.addRow(privacy_note)
        return tab

    def _build_timers_tab(self) -> QWidget:
        tab = QWidget(self)
        form = QFormLayout(tab)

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
        form.addRow("Ignored apps (process names):", self._ignored_apps)

        self._todo_nudges = QCheckBox("Gentle to-do nudges every (min):", tab)
        self._todo_nudge_min = QSpinBox(tab)
        self._todo_nudge_min.setRange(5, 240)
        form.addRow(self._todo_nudges, self._todo_nudge_min)

        self._dnd_enabled = QCheckBox("Do Not Disturb (no speech or popups; holds reminders)", tab)
        form.addRow(self._dnd_enabled)

        self._dnd_sched = QCheckBox("Scheduled quiet hours (HH:MM):", tab)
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

        self._hotkey_enabled = QCheckBox("Global show/hide shortcut:", tab)
        self._hotkey_combo = QLineEdit(tab)
        self._hotkey_combo.setMaximumWidth(120)
        self._hotkey_combo.setPlaceholderText("Ctrl+Alt+T")
        form.addRow(self._hotkey_enabled, self._hotkey_combo)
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

    def _build_updates_tab(self) -> QWidget:
        tab = QWidget(self)
        form = QFormLayout(tab)

        self._second_pet = QCheckBox("Show a second pet friend", tab)
        form.addRow(self._second_pet)

        self._update_check = QCheckBox("Check for new versions at startup (never auto-installs)", tab)
        form.addRow(self._update_check)

        self._update_manifest_url = QLineEdit(tab)
        self._update_manifest_url.setPlaceholderText("Optional public https://.../version.json")
        form.addRow("Manifest URL:", self._update_manifest_url)

        self._update_token = QLineEdit(tab)
        self._update_token.setEchoMode(QLineEdit.EchoMode.Password)
        self._update_token.setPlaceholderText("Optional read-only GitHub token (private repo)")
        form.addRow("GitHub Token:", self._update_token)

        check_btn = QPushButton("Check for Updates Now", tab)
        check_btn.clicked.connect(lambda: self.check_updates_requested.emit(self._collect_settings()))
        form.addRow(check_btn)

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

        self._ai_enabled = QCheckBox("Enable AI Chat && Push-to-Talk (Gemini API, off by default)", tab)
        form.addRow(self._ai_enabled)

        self._gemini_key = QLineEdit(tab)
        self._gemini_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._gemini_key.setPlaceholderText("Enter your own Gemini API key (DPAPI-encrypted)")
        form.addRow("Gemini API Key:", self._gemini_key)

        self._gemini_model = QComboBox(tab)
        for mid, label in SUPPORTED_MODELS:
            self._gemini_model.addItem(label, mid)
        form.addRow("Gemini Model:", self._gemini_model)

        note = QLabel(
            "Updates are check-only and never auto-installed (private repo: read-only PAT or public version.json). "
            "AI Chat sends only your typed text or push-to-talk clip with store=false — never screenshots or app/file names.",
            tab,
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #6B442A; background: #FDF0DF; border-radius: 6px; padding: 6px;")
        form.addRow(note)
        return tab

    def _load_values(self, s: AppSettings) -> None:
        idx = self._lang.findData(s.language)
        self._lang.setCurrentIndex(max(0, idx))
        self._voice_enabled.setChecked(s.voice_enabled)
        self._voice_muted.setChecked(s.voice_muted)
        self._volume_slider.setValue(max(0, min(100, s.voice_volume)))
        self._rate_slider.setValue(max(-5, min(5, s.voice_rate)))
        self._pitch_slider.setValue(max(-5, min(5, s.voice_pitch)))
        self._en_voice.setChecked(s.english_voice_enabled)
        self._bn_voice.setChecked(s.bangla_voice_enabled)
        self._azure_key.setText(s.azure_speech_key)
        self._azure_region.setText(s.azure_speech_region)
        self._size_slider.setValue(max(60, min(180, s.pet_scale)))
        self._bubble_size_slider.setValue(max(8, min(18, s.bubble_font_size)))
        skin_idx = self._skin.findData(s.skin)
        self._skin.setCurrentIndex(max(0, skin_idx))
        outfit_idx = self._outfit.findData(s.outfit)
        self._outfit.setCurrentIndex(max(0, outfit_idx))
        self._festivals.setChecked(s.festivals_enabled)
        self._eid_date.setText(s.eid_date)
        self._click_through.setChecked(s.click_through)
        self._window_walking.setChecked(s.window_walking_enabled)
        self._edge_climb.setChecked(s.edge_climb_enabled)
        self._second_pet.setChecked(s.second_pet_enabled)
        self._update_check.setChecked(s.update_check_enabled)
        self._update_manifest_url.setText(s.update_manifest_url)
        self._update_token.setText(s.update_github_token)
        self._ai_enabled.setChecked(s.ai_chat_enabled)
        self._gemini_key.setText(s.gemini_api_key)
        gm_idx = self._gemini_model.findData(s.gemini_model)
        self._gemini_model.setCurrentIndex(max(0, gm_idx))
        self._dark_mode.setChecked(s.dark_mode)
        self._reduced_motion.setChecked(s.reduced_motion)
        self._start_with_win.setChecked(s.start_with_windows)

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

    def _collect_settings(self) -> AppSettings:
        return replace(
            self._settings,
            language=str(self._lang.currentData()),
            voice_enabled=self._voice_enabled.isChecked(),
            voice_volume=self._volume_slider.value(),
            voice_rate=self._rate_slider.value(),
            voice_pitch=self._pitch_slider.value(),
            voice_muted=self._voice_muted.isChecked(),
            english_voice_enabled=self._en_voice.isChecked(),
            bangla_voice_enabled=self._bn_voice.isChecked(),
            azure_speech_key=self._azure_key.text().strip(),
            azure_speech_region=self._azure_region.text().strip().lower(),
            pet_scale=self._size_slider.value(),
            bubble_font_size=self._bubble_size_slider.value(),
            skin=str(self._skin.currentData()),
            outfit=str(self._outfit.currentData()),
            festivals_enabled=self._festivals.isChecked(),
            eid_date=self._eid_date.text().strip(),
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
            dark_mode=self._dark_mode.isChecked(),
            reduced_motion=self._reduced_motion.isChecked(),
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
            start_with_windows=self._start_with_win.isChecked(),
        )

    def _on_save(self) -> None:
        updated = self._collect_settings()
        self._storage.save_settings(updated)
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
            self, "Export TinyTufan Backup", "tinytufan_backup.json", "JSON Files (*.json)"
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
            self, "Restore TinyTufan Backup", "", "JSON Files (*.json)"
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
