"""Secure per-user secret protection using Windows DPAPI (via pywin32)."""

from __future__ import annotations

import base64
import logging
import sys

_PREFIX = "dpapi:"
logger = logging.getLogger("tinytufan.secrets")


def protect_secret(plaintext: str) -> str:
    """Encrypt a secret for the current Windows user account.

    Returns an empty string for empty input. Values already prefixed with
    ``dpapi:`` are returned unchanged.
    """
    clean = plaintext.strip()
    if not clean:
        return ""
    if clean.startswith(_PREFIX):
        return clean
    if sys.platform != "win32":
        logger.warning("DPAPI is unavailable on non-Windows; secret cannot be encrypted at rest.")
        return clean
    try:
        import win32crypt

        blob = win32crypt.CryptProtectData(
            clean.encode("utf-8"),
            "TinyTufan",
            None,
            None,
            None,
            0,
        )
        return _PREFIX + base64.b64encode(blob).decode("ascii")
    except Exception as exc:
        logger.warning("DPAPI encryption failed (%s); storing secret unprotected.", type(exc).__name__)
        return clean


def unprotect_secret(stored: str) -> str:
    """Decrypt a DPAPI-protected secret for the current Windows user account."""
    clean = stored.strip()
    if not clean:
        return ""
    if not clean.startswith(_PREFIX):
        return clean
    if sys.platform != "win32":
        return ""
    try:
        import win32crypt

        raw = base64.b64decode(clean[len(_PREFIX):].encode("ascii"))
        _, decrypted = win32crypt.CryptUnprotectData(raw, None, None, None, 0)
        return decrypted.decode("utf-8")
    except Exception:
        return ""
