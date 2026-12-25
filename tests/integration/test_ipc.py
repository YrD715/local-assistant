from PyQt6.QtNetwork import QLocalSocket

from local_assistant.core.targets import TargetRequest
from local_assistant.windows.ipc import InstanceGate


def test_single_instance_and_delivery(qtbot, tmp_path):
    gate = InstanceGate(tmp_path)
    assert gate.acquire()
    second = InstanceGate(tmp_path)
    received = []
    try:
        assert not second.acquire()
        gate.listen(received.append)
        request = TargetRequest.from_cli([str(tmp_path / "a.txt")])
        client = QLocalSocket()
        client.connectToServer(gate.name)
        qtbot.waitUntil(lambda: client.state() == QLocalSocket.LocalSocketState.ConnectedState)
        client.write(request.encode())
        client.flush()
        qtbot.waitUntil(lambda: received == [request])
        qtbot.waitUntil(lambda: client.bytesAvailable() > 0)
        assert bytes(client.readAll()) == b"OK\n"
        client.abort()
    finally:
        second.close()
        gate.close()
    third = InstanceGate(tmp_path)
    assert third.acquire()
    third.close()
