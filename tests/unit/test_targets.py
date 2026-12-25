import json

import pytest

from local_assistant.core.targets import MAX_FRAME, TargetRequest


def test_roundtrip(tmp_path):
    request = TargetRequest.from_cli([str(tmp_path / "a & b ü.txt")], True)
    assert TargetRequest.decode(request.encode()) == request


@pytest.mark.parametrize("payload", [
    b"{}\n",
    b"x" * (MAX_FRAME + 1),
    b'{"version":1,"id":"bad","paths":[],"private":false}\n',
], ids=["missing-fields", "oversized-frame", "bad-request-id"])
def test_bad_frame(payload):
    with pytest.raises(ValueError):
        TargetRequest.decode(payload)


def test_unknown_fields_and_relative_path():
    request = TargetRequest()
    data = json.loads(request.encode())
    data["command"] = "run"
    with pytest.raises(ValueError):
        TargetRequest.decode(json.dumps(data).encode() + b"\n")
    with pytest.raises(ValueError):
        TargetRequest(("relative",))
