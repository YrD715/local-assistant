import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PyQt6.QtGui import QImage

from local_assistant.inference.images import selected_image, synthetic_color
from local_assistant.inference.protocol import build_request
from local_assistant.inference.transport import ServerHTTPError, stream_completion


def test_synthetic_image_and_request():
    uri = synthetic_color("red")
    raw = base64.b64decode(uri.split(",", 1)[1])
    assert raw.startswith(b"\xff\xd8")
    image = QImage.fromData(raw)
    assert image.width() == 224
    assert image.pixelColor(10, 10).red() > 240
    payload = build_request("Color?", [], 4096, uri)
    assert payload["messages"][-1]["content"][1]["image_url"]["url"] == uri
    with pytest.raises(ValueError):
        build_request("Color?", [], 4096, "https://example.com/image.png")


def test_selected_image_is_resized(tmp_path):
    image = QImage(1600, 800, QImage.Format.Format_RGB888)
    image.fill(0)
    path = tmp_path / "sample.png"
    assert image.save(str(path))
    uri = selected_image(str(path))
    decoded = QImage.fromData(base64.b64decode(uri.split(",", 1)[1]))
    assert decoded.width() == 768
    assert decoded.height() == 384


class FakeServer(BaseHTTPRequestHandler):
    def do_POST(self):
        data = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.received = json.loads(data)
        if self.headers.get("Authorization") != "Bearer test-key":
            self.send_error(401)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b'data: {"choices":[{"delta":{"content":"hello"}}]}\n\n')
        self.wfile.write(
            b'data: {"choices":[],"usage":{"completion_tokens":1},'
            b'"timings":{"predicted_per_second":5.0}}\n\n'
        )
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *_):
        pass


def test_real_loopback_fake_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeServer)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        port = server.server_address[1]
        chunks = []
        payload = build_request("Hi", [], 4096)
        result = stream_completion(port, "test-key", payload, lambda: False, chunks.append)
        assert result.text == "hello"
        assert chunks == ["hello"]
        assert result.first_text is not None
        assert result.completion_tokens == 1
        assert result.tokens_per_second == 5.0
        assert server.received == payload
        with pytest.raises(ServerHTTPError) as exc:
            stream_completion(port, "wrong", payload, lambda: False, chunks.append)
        assert exc.value.status == 401
        assert stream_completion(port, "test-key", payload, lambda: True, chunks.append) is None
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)
