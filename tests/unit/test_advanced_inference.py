import pytest

from local_assistant.core.settings import Settings
from local_assistant.inference.capabilities import single_model_id, structured_result
from local_assistant.inference.gguf import ModelSelection
from local_assistant.inference.launch import arguments
from local_assistant.inference.protocol import build_request

FLAGS = ("--model --host --port --ctx-size --threads --api-key --n-gpu-layers "
         "--batch-size --ubatch-size --cache-type-k --cache-type-v --no-mmap "
         "--reasoning-budget --no-mmproj\n--flash-attn [on|off|auto]")


def test_advanced_launch_options(tmp_path):
    selected = ModelSelection(tmp_path / "model.gguf", None, "test", "text-only")
    settings = Settings(batch_size=128, micro_batch_size=64, cache_k="q8_0",
                        cache_v="q8_0", flash_attention="on", mmap_mode="off")
    args = arguments(settings, selected, FLAGS, 8081, "test")
    for flag, value in (("--batch-size", "128"), ("--ubatch-size", "64"),
                        ("--cache-type-k", "q8_0"), ("--flash-attn", "on"),
                        ("--reasoning-budget", "0")):
        assert args[args.index(flag) + 1] == value
    assert "--no-mmap" in args
    assert "--no-mmproj" in args
    with pytest.raises(ValueError):
        arguments(settings, selected, FLAGS.replace("--batch-size", ""), 8081, "test")


def test_sampling_and_model_identity():
    settings = Settings(max_output=256, temperature=0.1, top_k=20, top_p=0.8)
    body = build_request("Hi", [], 4096, settings=settings, model_id="actual-model")
    assert body["model"] == "actual-model"
    assert body["max_tokens"] == 256
    assert body["temperature"] == 0.1
    assert body["top_k"] == 20
    assert body["top_p"] == 0.8


def test_strict_json_and_external_model_list():
    assert structured_result('{"ready":true,"count":3}')
    assert not structured_result('{"ready":true,"count":3.0}')
    assert not structured_result('{"ready":true,"count":3,"action":"run"}')
    assert single_model_id(b'{"data":[{"id":"model"}]}') == "model"
    with pytest.raises(ValueError):
        single_model_id(b'{"data":[{"id":"one"},{"id":"two"}]}')


def test_invalid_options():
    with pytest.raises(ValueError):
        Settings(batch_size=64, micro_batch_size=128)
    with pytest.raises(ValueError):
        Settings(external_port=65536)
    with pytest.raises(ValueError):
        Settings(temperature=float("nan"))
