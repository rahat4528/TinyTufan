"""Tests for SingleInstanceGuard."""

import subprocess
import sys
import uuid

from tinytufan.app.single_instance import SingleInstanceGuard


def test_single_instance_blocks_second_process_and_signals_primary(qtbot) -> None:
    name = f"TinyTufan.Test.{uuid.uuid4().hex}"
    first = SingleInstanceGuard(server_name=name)

    try:
        assert first.acquire() is True
        assert first.is_primary is True

        script = (
            "from PySide6.QtCore import QCoreApplication; "
            "from tinytufan.app.single_instance import SingleInstanceGuard; "
            "app = QCoreApplication([]); "
            f"g = SingleInstanceGuard(server_name={name!r}); "
            "assert g.acquire() is False"
        )
        with qtbot.waitSignal(first.activation_requested, timeout=5000):
            proc = subprocess.Popen([sys.executable, "-c", script])

        assert proc.wait(timeout=5000) == 0
    finally:
        first.release()
