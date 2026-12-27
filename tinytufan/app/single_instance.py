"""Single-instance application guard using Qt local sockets."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


DEFAULT_SERVER_NAME = "TinyTufan.SingleInstance.v1"


class SingleInstanceGuard(QObject):
    """Ensures only one TinyTufan instance runs at a time.

    When a second instance starts, it notifies the primary instance to bring
    Tufan to the foreground and reports ``is_primary == False``.
    """

    activation_requested = Signal()

    def __init__(
        self,
        server_name: str = DEFAULT_SERVER_NAME,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._server_name = server_name
        self._server: QLocalServer | None = None
        self._is_primary = False

    @property
    def is_primary(self) -> bool:
        return self._is_primary

    def acquire(self) -> bool:
        """Attempt to claim primary ownership.

        Returns True if this process is the primary instance, False if another
        running instance was detected and signaled.
        """
        if self._is_primary:
            return True

        # Probe for an already-listening primary instance.
        probe = QLocalSocket()
        probe.connectToServer(self._server_name)
        if probe.waitForConnected(250):
            probe.write(b"SHOW\n")
            probe.flush()
            probe.waitForBytesWritten(250)
            probe.waitForReadyRead(250)
            probe.disconnectFromServer()
            if probe.state() != QLocalSocket.LocalSocketState.UnconnectedState:
                probe.waitForDisconnected(250)
            return False

        # Clean up any stale socket left behind after an unclean exit.
        QLocalServer.removeServer(self._server_name)

        server = QLocalServer(self)
        if not server.listen(self._server_name):
            return False

        server.newConnection.connect(self._on_new_connection)
        self._server = server
        self._is_primary = True
        return True

    def release(self) -> None:
        """Stop listening and clean up the local server."""
        if self._server is not None:
            self._server.close()
            self._server = None
        if self._is_primary:
            QLocalServer.removeServer(self._server_name)
            self._is_primary = False

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            socket.readyRead.connect(self._on_socket_ready_read)
            if socket.bytesAvailable() > 0:
                self._consume_socket(socket)

    def _on_socket_ready_read(self) -> None:
        sender = self.sender()
        if isinstance(sender, QLocalSocket):
            self._consume_socket(sender)

    def _consume_socket(self, socket: QLocalSocket) -> None:
        data = bytes(socket.readAll()).decode("utf-8", errors="ignore").strip().upper()
        if data == "SHOW":
            self.activation_requested.emit()
            socket.write(b"OK\n")
            socket.flush()
        socket.disconnectFromServer()
