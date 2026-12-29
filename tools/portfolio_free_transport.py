"""Zero-cost OpenRouter transport for public portfolio engineering."""
import hashlib
import json
import os
from decimal import Decimal
from urllib.request import Request, urlopen

BASE = "https://openrouter.ai/api/v1"

def qualify(model, catalog):
    if not model.endswith(":free"):
        raise ValueError("Explicit free model required")
    matches = [m for m in catalog["data"] if m["id"] == model]
    if len(matches) != 1:
        raise ValueError("Model unavailable or ambiguous")
    m = matches[0]
    prices = m["pricing"]
    if not {"prompt", "completion"} <= prices.keys():
        raise ValueError("Incomplete pricing")
    if any(Decimal(str(v)) != 0 for v in prices.values()):
        raise ValueError("Nonzero or unknown pricing")
    if "structured_outputs" not in m.get("supported_parameters", []):
        raise ValueError("Structured output support required")
    return model

def select_model(catalog, preferred=None):
    if preferred:
        return qualify(preferred, catalog)
    candidates = []
    for entry in catalog['data']:
        try:
            qualify(entry['id'], catalog)
        except (ValueError, KeyError, ArithmeticError, TypeError):
            continue
        candidates.append(entry)
    if not candidates:
        raise RuntimeError('No eligible free structured-output model')
    return sorted(candidates, key=lambda m: (-m.get('context_length', 0), m['id']))[0]['id']

def build_payload(body, model):
    fmt = body["text"]["format"]
    return {
        "model": model,
        "messages": [{"role": "system", "content": body["instructions"]},
                     {"role": "user", "content": body["input"]}],
        "temperature": 0,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": fmt["name"], "strict": True, "schema": fmt["schema"]}},
        "provider": {"allow_fallbacks": False, "require_parameters": True,
                     "max_price": {"prompt": 0, "completion": 0, "request": 0}},
        "usage": {"include": True},
    }

def complete(body):
    preferred = os.environ.get("OPENROUTER_FREE_MODEL")
    if os.environ.get("OPENROUTER_REQUIRE_EXPLICIT_MODEL", "").lower() == "true" and not preferred:
        raise RuntimeError("OPENROUTER_FREE_MODEL is required for deterministic inference")
    key = os.environ["OPENROUTER_API_KEY"]
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    with urlopen(Request(BASE + "/models", headers=headers)) as response:
        model = select_model(json.load(response), preferred)
    payload = build_payload(body, model)
    request_sha256 = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()
    with urlopen(Request(BASE + "/chat/completions", data=json.dumps(payload).encode(), headers=headers)) as response:
        result = json.load(response)
    choice = result["choices"][0]
    if choice["finish_reason"] != "stop":
        raise RuntimeError("Incomplete inference")
    usage = result.get("usage", {})
    if "cost" not in usage or Decimal(str(usage["cost"])) != 0:
        raise RuntimeError("Zero cost not confirmed")
    output = json.loads(choice["message"]["content"])
    return output, {"id": result["id"], "model": result["model"], "usage": usage, "request_sha256": request_sha256}
