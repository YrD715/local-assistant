"""Single-instance lock and same-user Qt local IPC. One bounded request per socket."""

import hashlib
import os
import time
from collections import deque
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QLockFile, QObject, QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from local_assistant.core.support import event
from local_assistant.core.targets import MAX_FRAME, TargetRequest

MAX_CLIENTS = 8


class InstanceGate(QObject):
    def __init__(self, root: Path) -> None:
        super().__init__()
        identity = os.path.normcase(os.path.abspath(root))
        self.name = "LocalAssistant-" + hashlib.sha256(identity.encode()).hexdigest()[:32]
        self.lock = QLockFile(str(root / "instance.lock"))
        self.lock.setStaleLockTime(0)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.setMaxPendingConnections(MAX_CLIENTS)
        self.clients: dict[QLocalSocket, bytearray] = {}
        self.seen: deque[str] = deque(maxlen=256)
        self.owned = False

    def acquire(self) -> bool:
        self.owned = self.lock.tryLock(0)
        return self.owned

    def listen(self, receiver: Callable[[TargetRequest], None]) -> None:
        if not self.owned:
            raise RuntimeError("Instance lock not held")
        # Only the lock owner may remove a stale endpoint.
        QLocalServer.removeServer(self.name)
        if not self.server.listen(self.name):
            raise OSError("Could not open the assistant's local IPC endpoint")
        self.server.newConnection.connect(lambda: self._accept(receiver))

    def _accept(self, receiver: Callable[[TargetRequest], None]) -> None:
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            if sock is None:
                break
            if len(self.clients) >= MAX_CLIENTS:
                sock.abort()
                sock.deleteLater()
                continue
            sock.setReadBufferSize(MAX_FRAME + 1)
            self.clients[sock] = bytearray()
            timer = QTimer(sock)
            timer.setSingleShot(True)
            timer.timeout.connect(sock.abort)
            timer.start(3000)
            sock.disconnected.connect(lambda s=sock: self._drop(s))
            sock.readyRead.connect(lambda s=sock: self._read(s, receiver))
            self._read(sock, receiver)

    def _drop(self, sock: QLocalSocket) -> None:
        self.clients.pop(sock, None)
        sock.deleteLater()

    def _read(self, sock: QLocalSocket, receiver: Callable[[TargetRequest], None]) -> None:
        if sock not in self.clients:
            return
        buffer = self.clients[sock]
        buffer.extend(bytes(sock.readAll()))
        if len(buffer) > MAX_FRAME:
            self._reply(sock, b"ERR\n")
            return
        if b"\n" not in buffer:
            return
        try:
            request = TargetRequest.decode(bytes(buffer))
            if request.request_id not in self.seen:
                receiver(request)
                self.seen.append(request.request_id)
        except Exception as exc:
            event("IPC_REQUEST_REJECTED", exc)
            # Do not return or log private target data.
            self._reply(sock, b"ERR\n")
        else:
            self._reply(sock, b"OK\n")

    def _reply(self, sock: QLocalSocket, reply: bytes) -> None:
        self.clients.pop(sock, None)
        sock.write(reply)
        sock.flush()
        sock.disconnectFromServer()

    def forward(self, request: TargetRequest, timeout: float = 6.0) -> bool:
        frame = request.encode()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            sock = QLocalSocket()
            sock.connectToServer(self.name)
            if sock.waitForConnected(250):
                if sock.write(frame) != len(frame):
                    sock.abort()
                    return False
                sock.flush()
                reply = bytearray()
                while time.monotonic() < deadline:
                    if sock.bytesAvailable() or sock.waitForReadyRead(200):
                        reply.extend(bytes(sock.readAll()))
                        if b"\n" in reply or len(reply) > 32:
                            sock.abort()
                            return reply == b"OK\n"
                    if sock.state() == QLocalSocket.LocalSocketState.UnconnectedState:
                        break
                sock.abort()
            time.sleep(0.05)
        return False

    def close(self) -> None:
        for sock in tuple(self.clients):
            sock.abort()
        self.clients.clear()
        self.server.close()
        if self.owned:
            QLocalServer.removeServer(self.name)
            self.lock.unlock()
            self.owned = False
