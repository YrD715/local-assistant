import struct

import pytest

from local_assistant.core.settings import Settings
from local_assistant.inference.gguf import GGUFError, metadata, select_model
from local_assistant.inference.launch import arguments
from local_assistant.inference.protocol import StreamParser, build_request


def fixture_gguf(path, entries):
    def string(value):
        raw = value.encode()
        return struct.pack("<Q", len(raw)) + raw

    data = b"GGUF" + struct.pack("<IQQ", 3, 0, len(entries))
    for key, value in entries.items():
        data += string(key) + struct.pack("<I", 8) + string(value)
    path.write_bytes(data)


def test_matching_projector_and_cpu_arguments(tmp_path):
    model = tmp_path / "Example-Q4_K_M.gguf"
    projector = tmp_path / "mmproj-Example-f16.gguf"
    fixture_gguf(model, {"general.architecture": "example", "general.name": "Example"})
    fixture_gguf(projector, {"general.architecture": "clip"})
    selected = select_model(str(model))
    assert selected.projector == projector
    flags = ("--model --host --port --ctx-size --threads --api-key --parallel "
             "--n-gpu-layers --mmproj --no-mmproj-offload --no-webui")
    args = arguments(Settings(), selected, flags, 12345, "test-key")
    assert args[args.index("--host") + 1] == "127.0.0.1"
    assert args[args.index("--n-gpu-layers") + 1] == "0"
    assert "--no-mmproj-offload" in args
    assert "--tools" not in args


def test_generic_projector_requires_override(tmp_path):
    model = tmp_path / "Example.gguf"
    projector = tmp_path / "mmproj.gguf"
    fixture_gguf(model, {"general.architecture": "example"})
    fixture_gguf(projector, {"general.architecture": "clip"})
    assert select_model(str(model)).projector is None
    assert select_model(str(model), str(projector)).projector == projector


def test_invalid_header(tmp_path):
    model = tmp_path / "broken.gguf"
    model.write_bytes(b"GGUF")
    with pytest.raises(GGUFError):
        metadata(model)


def test_stream_chunks():
    stream = StreamParser()
    assert stream.feed(b'data: {"choices":[{"delta":{"content":"he') == []
    assert stream.feed(b'llo"}}]}\n\n') == ["hello"]
    assert stream.feed(b"data: [DONE]\n\n") == []
    assert stream.done


def test_context_budget():
    assert build_request("Help?", [], 4096)["stream"]
    with pytest.raises(ValueError):
        build_request("x" * 10000, [], 512)
