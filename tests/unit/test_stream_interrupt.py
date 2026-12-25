import socket

from local_assistant.inference.transport import StreamInterrupt


def test_interrupt_wakes_socket():
    left, right = socket.socketpair()
    try:
        interrupt = StreamInterrupt()
        interrupt.attach(left)
        interrupt.interrupt()
        right.settimeout(1)
        assert right.recv(1) == b""
        interrupt.detach()
    finally:
        left.close()
        right.close()


def test_interrupt_before_attach():
    left, right = socket.socketpair()
    try:
        interrupt = StreamInterrupt()
        interrupt.interrupt()
        interrupt.attach(left)
        right.settimeout(1)
        assert right.recv(1) == b""
    finally:
        left.close()
        right.close()
