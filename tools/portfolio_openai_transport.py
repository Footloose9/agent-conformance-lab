"""OpenAI Responses API transport for the Luna federated review lane."""
import hashlib
import json
import os
from urllib.request import Request, urlopen

BASE = "https://api.openai.com/v1/responses"


def _output_text(value):
    if isinstance(value, dict):
        if value.get("type") == "output_text" and isinstance(value.get("text"), str):
            return value["text"]
        for child in value.values():
            found = _output_text(child)
            if found is not None:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _output_text(child)
            if found is not None:
                return found
    return None


def build_payload(body, model):
    fmt = body["text"]["format"]
    return {
        "model": model,
        "store": False,
        "input": [
            {
                "role": "system",
                "content": [{"type": "input_text", "text": body["instructions"]}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": body["input"]}],
            },
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": fmt["name"],
                "strict": True,
                "schema": fmt["schema"],
            }
        },
        "reasoning": {"effort": os.environ.get("OPENAI_REASONING_EFFORT", "high")},
    }


def complete(body):
    key = os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("OPENAI_MODEL")
    if not key:
        raise RuntimeError("OPENAI_API_KEY is required for the OpenAI Luna route")
    if model != "gpt-5.6-luna":
        raise RuntimeError("OPENAI_MODEL must be explicitly set to gpt-5.6-luna")
    payload = build_payload(body, model)
    request_sha256 = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()
    request = Request(
        BASE,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=300) as response:
        result = json.loads(response.read().decode("utf-8"))
    if result.get("status") != "completed":
        raise RuntimeError("OpenAI Responses API returned an incomplete response")
    text = _output_text(result.get("output"))
    if text is None:
        raise RuntimeError("OpenAI Responses API returned no output text")
    output = json.loads(text)
    return output, {
        "id": result.get("id"),
        "model": result.get("model"),
        "usage": result.get("usage", {}),
        "request_sha256": request_sha256,
        "provider": "openai-platform-api",
        "reasoning_effort": payload["reasoning"]["effort"],
    }
