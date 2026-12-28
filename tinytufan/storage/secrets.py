"""Secure per-user secret protection using Windows DPAPI (via pywin32)."""

from __future__ import annotations

import base64
import logging
import sys

_PREFIX = "dpapi:"
_PLAIN_PREFIX = "plain:"
logger = logging.getLogger("tinytufan.secrets")
_last_fallback_used = False


def is_secret_unprotected(stored: str) -> bool:
    """Return True if a non-empty stored secret lacks DPAPI encryption."""
    clean = stored.strip()
    if not clean:
        return False
    return not clean.startswith(_PREFIX)


def consume_plain_fallback_warning() -> bool:
    """Return True once after protect_secret falls back to plaintext ('plain:')."""
    global _last_fallback_used
    used = _last_fallback_used
    _last_fallback_used = False
    return used


def protect_secret(plaintext: str) -> str:
    """Encrypt a secret for the current Windows user account.

    Returns an empty string for empty input. Protected values are prefixed with
    ``dpapi:``. When DPAPI is unavailable or fails, returns ``plain:<secret>``
    and logs a warning so the unprotected state is explicit.
    """
    global _last_fallback_used
    clean = plaintext.strip()
    if not clean:
        return ""
    if clean.startswith(_PREFIX):
        return clean
    if clean.startswith(_PLAIN_PREFIX):
        clean = clean[len(_PLAIN_PREFIX):]
        if not clean:
            return ""
    if sys.platform != "win32":
        _last_fallback_used = True
        logger.warning(
            "DPAPI is unavailable on non-Windows; marking stored secret with '%s'.",
            _PLAIN_PREFIX,
        )
        return _PLAIN_PREFIX + clean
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
        _last_fallback_used = True
        logger.warning(
            "DPAPI encryption failed (%s); marking stored secret with '%s'.",
            type(exc).__name__,
            _PLAIN_PREFIX,
        )
        return _PLAIN_PREFIX + clean


def unprotect_secret(stored: str) -> str:
    """Decrypt a DPAPI-protected secret or unwrap a 'plain:' fallback value."""
    clean = stored.strip()
    if not clean:
        return ""
    if clean.startswith(_PLAIN_PREFIX):
        return clean[len(_PLAIN_PREFIX):]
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
        logger.warning("DPAPI decryption failed; returning empty secret.")
        return ""
