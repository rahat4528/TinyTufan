"""Chrome Native Messaging host for Tufan's Instagram Reels counter (zero open ports).

Speaks Chrome's standard stdio protocol (4-byte little-endian length prefix + UTF-8 JSON).
Accepts ONLY ``ping`` and ``reel_view`` (validated Reel ID string) — never URLs, messages,
cookies, captions, or arbitrary commands.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import struct
import sys
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from tufan.storage.database import Storage, default_data_dir

HOST_NAME = "com.tufan.reels"
FIXED_CHROME_EXTENSION_ID = "cimjibkofboklfbjlbjmodnnjaemhcga"
MAX_MESSAGE_BYTES = 64 * 1024
_REEL_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,40}$")
_EXT_ID_RE = re.compile(r"^[a-p]{32}$")


def derive_extension_id_from_key(pubkey_b64: str) -> str:
    """Derive Chrome's 32-char extension ID from a base64 SPKI public key."""
    der = base64.b64decode(pubkey_b64.strip())
    digest = hashlib.sha256(der).hexdigest()[:32]
    return "".join(chr(ord("a") + int(ch, 16)) for ch in digest)


def read_native_message(stream: BinaryIO) -> dict | None:
    """Read one length-prefixed JSON message from Chrome native messaging stdin."""
    header = stream.read(4)
    if len(header) < 4:
        return None
    (length,) = struct.unpack("<I", header)
    if length <= 0 or length > MAX_MESSAGE_BYTES:
        return None
    raw = stream.read(length)
    if len(raw) < length:
        return None
    obj = json.loads(raw.decode("utf-8"))
    return obj if isinstance(obj, dict) else None


def write_native_message(stream: BinaryIO, payload: dict) -> None:
    """Write one length-prefixed JSON message to Chrome native messaging stdout."""
    data = json.dumps(payload, ensure_ascii=True).encode("utf-8")
    stream.write(struct.pack("<I", len(data)))
    stream.write(data)
    stream.flush()


def handle_native_message(
    msg: dict,
    storage: Storage,
    now: datetime | None = None,
) -> dict:
    """Process one validated message from the Chrome Reels extension."""
    dt = now or datetime.now()
    msg_type = str(msg.get("type", "")).strip().lower()
    settings = storage.load_settings()

    if msg_type == "ping":
        storage.record_reels_heartbeat(now=dt)
        total, pc, phone = storage.get_reels_breakdown(dt)
        return {
            "ok": True,
            "connected": True,
            "paused": bool(settings.reels_paused or not settings.reels_counter_enabled),
            "total": total,
            "pc": pc,
            "phone": phone,
        }

    if msg_type == "reel_view":
        storage.record_reels_heartbeat(now=dt)
        reel_id = str(msg.get("reel_id", "")).strip()
        if not _REEL_ID_RE.match(reel_id):
            return {"ok": False, "error": "invalid_reel_id"}
        if settings.reels_paused or not settings.reels_counter_enabled:
            total, pc, phone = storage.get_reels_breakdown(dt)
            return {
                "ok": True,
                "counted": False,
                "reason": "paused",
                "total": total,
                "pc": pc,
                "phone": phone,
            }
        was_new, _ = storage.record_pc_reel(reel_id, now=dt)
        total, pc, phone = storage.get_reels_breakdown(dt)
        return {
            "ok": True,
            "counted": was_new,
            "total": total,
            "pc": pc,
            "phone": phone,
        }

    return {"ok": False, "error": "unsupported_type"}


def run_native_host(
    stdin: BinaryIO | None = None,
    stdout: BinaryIO | None = None,
    db_path: Path | None = None,
) -> int:
    """Serve native messaging messages over stdio until Chrome closes the pipe."""
    in_stream = stdin if stdin is not None else sys.stdin.buffer
    out_stream = stdout if stdout is not None else sys.stdout.buffer
    store = Storage(db_path)
    try:
        while True:
            try:
                msg = read_native_message(in_stream)
            except Exception:
                write_native_message(out_stream, {"ok": False, "error": "malformed_message"})
                continue
            if msg is None:
                break
            resp = handle_native_message(msg, store)
            write_native_message(out_stream, resp)
    finally:
        store.close()
    return 0


def write_native_host_manifest(
    extension_id: str,
    target_exe: Path | None = None,
    output_dir: Path | None = None,
) -> Path:
    """Create wrapper script + Chrome native host JSON manifest (no open network ports)."""
    clean_id = extension_id.strip().lower()
    if not _EXT_ID_RE.match(clean_id):
        raise ValueError("Chrome Extension ID must be 32 lowercase letters (a-p).")

    out_dir = output_dir if output_dir is not None else (default_data_dir() / "native_host")
    out_dir.mkdir(parents=True, exist_ok=True)
    exe = target_exe if target_exe is not None else Path(sys.executable)
    wrapper = out_dir / "tufan_reels_host.cmd"

    if getattr(sys, "frozen", False) or exe.name.lower() == "tufan.exe":
        cmd_line = f'"{exe}" --reels-native-host'
    else:
        main_py = Path(__file__).resolve().parents[2] / "main.py"
        cmd_line = f'"{exe}" "{main_py}" --reels-native-host'
    wrapper.write_text(f"@echo off\r\n{cmd_line}\r\n", encoding="utf-8")

    manifest_path = out_dir / f"{HOST_NAME}.json"
    manifest = {
        "name": HOST_NAME,
        "description": "Tufan local Instagram Reels counter bridge (stdio only, no open port)",
        "path": str(wrapper.resolve()),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{clean_id}/"],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path


def register_chrome_native_host(manifest_path: Path) -> bool:
    """Register the native messaging host under HKCU for Google Chrome (no admin needed)."""
    if sys.platform != "win32":
        return False
    import winreg

    key_path = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}"
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(manifest_path.resolve()))
        return True
    except OSError:
        return False


def register_default_chrome_native_host(
    target_exe: Path | None = None,
    output_dir: Path | None = None,
) -> tuple[bool, Path]:
    """Write manifest using the fixed Chrome extension ID and register it in HKCU."""
    manifest = write_native_host_manifest(
        FIXED_CHROME_EXTENSION_ID,
        target_exe=target_exe,
        output_dir=output_dir,
    )
    return register_chrome_native_host(manifest), manifest


def unregister_chrome_native_host(output_dir: Path | None = None) -> bool:
    """Remove Chrome native messaging HKCU registration and wrapper/manifest folder."""
    removed_key = True
    if sys.platform == "win32":
        import winreg

        key_path = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}"
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
        except FileNotFoundError:
            pass
        except OSError:
            removed_key = False

    out_dir = output_dir if output_dir is not None else (default_data_dir() / "native_host")
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    return removed_key
