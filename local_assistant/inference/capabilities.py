"""Pure validation for synthetic model checks. No model-produced actions."""

import json


def structured_result(text: str) -> bool:
    """Accept exactly the requested JSON shape and value (no code fences)."""
    try:
        result = json.loads(text)
    except (ValueError, TypeError):
        return False
    return (
        isinstance(result, dict) and set(result) == {"ready", "count"}
        and result["ready"] is True and type(result["count"]) is int and result["count"] == 3
    )


def single_model_id(payload: bytes) -> str:
    """Accept a single advertised model; do not route or download a model."""
    if len(payload) > 262144:
        raise ValueError("Server model list exceeds the limit.")
    obj = json.loads(payload)
    if not isinstance(obj, dict) or not isinstance(obj.get("data"), list):
        raise ValueError("Invalid models endpoint response.")
    models = obj["data"]
    if len(models) != 1 or not isinstance(models[0], dict):
        raise ValueError("Existing server must advertise exactly one model.")
    name = models[0].get("id")
    if not isinstance(name, str) or not name.strip() or len(name) > 4096:
        raise ValueError("Server did not report a valid model ID.")
    return name
