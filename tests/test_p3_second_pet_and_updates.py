"""Tests for optional second pet friend and check-only update notifier."""

import io
import json
import urllib.error

import pytest

from tinytufan.app.logging_setup import redact_secrets
from tinytufan.app.updater import (
    UpdateCheckError,
    check_for_update,
    is_newer_version,
    parse_version,
)
from tinytufan.storage.database import AppSettings, Storage
from tinytufan.ui.friend_pet import FriendPetWindow, pick_companion_skin
from tinytufan.ui.pet_window import PetWindow
from tinytufan.ui.settings_window import SettingsWindow


def test_version_comparison() -> None:
    assert parse_version("v1.2.3") == (1, 2, 3)
    assert is_newer_version("v1.1.0", "1.0.0") is True
    assert is_newer_version("v1.0.0", "1.0.0") is False
    assert is_newer_version("0.9.9", "1.0.0") is False
    assert is_newer_version("v2.0.0", "2.0.0-rc.1") is True
    assert is_newer_version("2.0.0-rc.1", "2.0.0") is False


def test_update_check_github_and_private_repo_token() -> None:
    seen_headers: dict[str, str] = {}

    def fake_open(req, timeout):
        seen_headers.update({k.lower(): v for k, v in req.header_items()})
        return json.dumps(
            {
                "tag_name": "v1.2.0",
                "html_url": "https://github.com/rahat4528/TinyTufan/releases/tag/v1.2.0",
                "body": "Bug fixes and new outfits",
            }
        ).encode("utf-8")

    info = check_for_update("1.0.0", github_token="github_pat_fake123", opener=fake_open)
    assert info is not None
    assert info.latest_version == "1.2.0"
    assert info.source == "github"
    assert seen_headers.get("authorization") == "Bearer github_pat_fake123"

    # Up-to-date returns None
    assert check_for_update("1.2.0", github_token="github_pat_fake123", opener=fake_open) is None

    # Private repo 404 without token gives clear guidance
    def fake_404(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b""))

    with pytest.raises(UpdateCheckError, match="404"):
        check_for_update("1.0.0", opener=fake_404)


def test_update_check_manifest_and_https_guard() -> None:
    with pytest.raises(UpdateCheckError, match="https://"):
        check_for_update("1.0.0", manifest_url="http://example.com/version.json")

    def fake_manifest(req, timeout):
        return json.dumps(
            {"version": "1.3.0", "url": "https://example.com/releases/1.3.0", "notes": "Fresh"}
        ).encode("utf-8")

    info = check_for_update(
        "1.0.0", manifest_url="https://example.com/version.json", opener=fake_manifest
    )
    assert info is not None
    assert info.source == "manifest"
    assert info.latest_version == "1.3.0"


def test_github_token_redacted_and_dpapi_persisted(tmp_path) -> None:
    assert "github_pat_secret999" not in redact_secrets("err github_pat_secret999 oops")
    storage = Storage(tmp_path / "tinytufan.db")
    try:
        s = AppSettings(
            second_pet_enabled=True,
            update_check_enabled=True,
            update_manifest_url="https://example.com/v.json",
            update_github_token="github_pat_testtoken",
        )
        storage.save_settings(s)
        loaded = storage.load_settings()
        assert loaded.second_pet_enabled is True
        assert loaded.update_check_enabled is True
        assert loaded.update_manifest_url == "https://example.com/v.json"
        assert loaded.update_github_token == "github_pat_testtoken"

        dlg = SettingsWindow(storage, loaded)
        collected = dlg._collect_settings()
        assert collected.second_pet_enabled is True
        assert collected.update_check_enabled is True
        assert collected.update_manifest_url == "https://example.com/v.json"
        assert collected.update_github_token == "github_pat_testtoken"
    finally:
        storage.close()


def test_second_pet_companion_and_menu_toggle(qtbot) -> None:
    assert pick_companion_skin("deshi_rooster") == "deshi_rooster"

    friend = FriendPetWindow(primary_skin="deshi_rooster", primary_scale=100)
    qtbot.addWidget(friend)
    assert friend.skin == "deshi_rooster"
    friend.set_primary_skin("deshi_rooster")
    assert friend.skin == "deshi_rooster"
    friend.start()
    assert friend.isVisible() is True
    friend.stop()
    assert friend.isVisible() is False

    win = PetWindow()
    qtbot.addWidget(win)
    win.set_second_pet(True)
    menu = win.build_context_menu()
    settings_menu = next(a.menu() for a in menu.actions() if a.text() == "Settings")
    acts = [a for a in settings_menu.actions() if a.text() == "Second pet friend"]
    assert len(acts) == 1
    assert acts[0].isChecked() is True
