# Tufan Audit (`1.2.0`, Deshi Rooster)

> Note: Code version is **`1.2.0`**. See `MANUAL_CHECKLIST.md` for optional manual Windows / clean-PC checks.

| Requirement | Status | Evidence / Notes |
|---|---|---|
| One name: **Tufan** (`tufan` package, `Tufan.exe`, `Tufan-portable.zip`, `%APPDATA%\Tufan`, `Tufan.lnk`) | **Pass** | Renamed across code, scripts, docs, icon (`assets/tufan.ico`), and shortcuts; old `CHANGELOG.md` history preserved |
| Safe migration of data, DPAPI keys, WAVs, photos, backups & autostart | **Pass** | Copy-only `migrate_legacy_data()`, `migrate_legacy_autostart()`, `tinytufan-backup` compat, tested live with Windows DPAPI |
| Real rooster/chicken WAV sounds + `Test sound` button + Mute & DND | **Pass** | 5 Public Domain WAVs in `rooster-sounds/` (not confirmed Deshi breed); `Test sound` in Settings; Mute & DND suppress playback; manual `Crow now!` bypasses 20 s gap |
| AI chat replies follow rooster sound rule (bubbles + WAV, no TTS) | **Pass** | Routed through `say()` in `tufan/app/bootstrap.py` |
| Simple install (`Tufan-portable.zip` -> `Tufan.exe`; devs -> `.\run.bat`; helpers in `scripts/`) | **Pass (local build/ZIP) / Needs clean-PC check** | `scripts/build.bat` produces `dist\Tufan\Tufan.exe` & `dist\Tufan-portable.zip`; fresh clone & spaced-path ZIP launch tested locally |
| Dedicated Study Mode (external PDF reader guard + duration + `%PDF-` check + drag lock) | **Pass (unit/UI) / Needs live Windows PDF check** | Not an embedded reader; locks Tufan menus/dragging/hotkeys; caps auto-reopens; water/eye/posture break bubbles stay on unless DND |
| Azure region allowlist & DPAPI `'plain:'` fallback warning | **Pass** | `KNOWN_AZURE_REGIONS` enforced on load/restore/URL; non-DPAPI fallback marked `plain:` + surfaced visibly |
| GitHub Actions CI workflow | **Blocked (OAuth scope)** | Updated template at `docs/ci.yml.example`; pushing `.github/workflows/ci.yml` requires `gh auth refresh -s workflow` or web UI |
| Publish `v1.2.0` release | **Pass (user-approved)** | Published from merged `main` with `Tufan-portable.zip` (clean-PC & real-hardware checks noted in release body) |
