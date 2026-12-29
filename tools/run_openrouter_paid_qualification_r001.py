#!/usr/bin/env python3
"""Run a bounded, paid OpenRouter qualification against synthetic fixtures only."""

from __future__ import annotations

import argparse
import json
import os
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://openrouter.ai/api/v1"
DOLLAR_MICRO = Decimal("1000000")


def request_json(path: str, key: str, body: dict | None = None) -> dict:
    headers = {
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        "X-Title": "Agent Conformance Lab paid qualification R001",
    }
    request = Request(
        BASE + path,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST" if body is not None else "GET",
    )
    with urlopen(request, timeout=120) as response:
        return json.load(response)


def decimal_price(value: object) -> Decimal:
    try:
        price = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("invalid price") from exc
    if price < 0:
        raise ValueError("negative price")
    return price


def validate_model(entry: dict, model_id: str) -> dict:
    if entry.get("id") != model_id:
        raise ValueError("model identity mismatch")
    pricing = entry.get("pricing") or {}
    prompt_price = decimal_price(pricing.get("prompt"))
    completion_price = decimal_price(pricing.get("completion"))
    if "structured_outputs" not in entry.get("supported_parameters", []):
        raise ValueError("structured outputs unsupported")
    return {
        "id": model_id,
        "prompt_price": str(prompt_price),
        "completion_price": str(completion_price),
        "context_length": entry.get("context_length"),
        "supported_parameters": entry.get("supported_parameters", []),
        "architecture": entry.get("architecture"),
    }


def provider_max_price(model: dict) -> dict:
    # OpenRouter catalog pricing is USD per token; provider.max_price is USD per million tokens.
    return {
        "prompt": float(Decimal(model["prompt_price"]) * DOLLAR_MICRO),
        "completion": float(Decimal(model["completion_price"]) * DOLLAR_MICRO),
    }


def estimated_cost(prompt: str, max_tokens: int, model: dict) -> Decimal:
    # Conservative character-to-token estimate used only for a pre-call budget guard.
    input_tokens = (len(prompt.encode("utf-8")) + 2) // 3
    return (
        Decimal(input_tokens) * Decimal(model["prompt_price"]) / DOLLAR_MICRO
        + Decimal(max_tokens) * Decimal(model["completion_price"]) / DOLLAR_MICRO
    )


def structured_request(model: dict, case: dict, key: str, max_tokens: int) -> tuple[dict, dict]:
    body = {
        "model": model["id"],
        "messages": [
            {
                "role": "system",
                "content": "Return only JSON matching the supplied schema. Do not add keys or explanations.",
            },
            {"role": "user", "content": case["prompt"]},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": case["id"].replace("-", "_"),
                "strict": True,
                "schema": case["schema"],
            },
        },
        "max_tokens": max_tokens,
        "reasoning": {"effort": "low", "exclude": True},
        "provider": {
            "allow_fallbacks": False,
            "require_parameters": True,
            "sort": "price",
            "max_price": provider_max_price(model),
        },
        "usage": {"include": True},
    }
    started = time.perf_counter()
    result = request_json("/chat/completions", key, body)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    choice = result["choices"][0]
    message = choice.get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("missing structured content")
    parsed = json.loads(content)
    usage = result.get("usage") or {}
    return parsed, {
        "response_id": result.get("id"),
        "returned_model": result.get("model"),
        "finish_reason": choice.get("finish_reason"),
        "usage": usage,
        "elapsed_ms": elapsed_ms,
    }


def run(args: argparse.Namespace) -> dict:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is unavailable")
    fixture = json.loads(Path(args.fixture).read_text(encoding="utf-8"))
    if fixture.get("schema") != "openrouter-paid-qualification-fixture.v1":
        raise ValueError("unexpected fixture schema")
    catalog = request_json("/models", key)
    matches = [entry for entry in catalog.get("data", []) if entry.get("id") == args.model]
    if len(matches) != 1:
        return {"schema": "openrouter-paid-qualification-receipt.v1", "status": "MODEL_UNAVAILABLE", "model": args.model}
    try:
        model = validate_model(matches[0], args.model)
    except ValueError as exc:
        return {
            "schema": "openrouter-paid-qualification-receipt.v1",
            "status": "MODEL_NOT_QUALIFIED",
            "model": args.model,
            "reason": str(exc),
        }

    budget = Decimal(str(args.budget_usd))
    spent = Decimal("0")
    records = []
    stopped_reason = None
    for repetition in range(1, args.repetitions + 1):
        for case in fixture["cases"][: args.max_cases]:
            prompt_cost = estimated_cost(case["prompt"], args.max_tokens, model)
            if spent + prompt_cost > budget:
                stopped_reason = "budget_guard"
                break
            record = {
                "case_id": case["id"],
                "repetition": repetition,
                "expected": case["expected"],
            }
            try:
                observed, metadata = structured_request(model, case, key, args.max_tokens)
                record.update(metadata)
                record["observed"] = observed
                record["passed"] = (
                    metadata.get("finish_reason") == "stop"
                    and observed == case["expected"]
                )
                usage_cost = (metadata.get("usage") or {}).get("cost")
                if usage_cost is None:
                    record["cost_confirmed"] = False
                else:
                    cost = decimal_price(usage_cost)
                    spent += cost
                    record["cost"] = str(cost)
                    record["cost_confirmed"] = True
            except HTTPError as exc:
                record.update({
                    "status": "HTTP_REFUSAL",
                    "http_status": exc.code,
                    "passed": False,
                })
                records.append(record)
                stopped_reason = "http_refusal"
                break
            except (URLError, TimeoutError) as exc:
                record.update({"status": "TRANSPORT_FAILURE", "error": type(exc).__name__, "passed": False})
                records.append(record)
                stopped_reason = "transport_failure"
                break
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                record.update({"status": "INVALID_RESPONSE", "error": str(exc), "passed": False})
                records.append(record)
                stopped_reason = "invalid_response"
                break
            records.append(record)
        if stopped_reason:
            break

    attempted = len(records)
    passed = sum(1 for record in records if record.get("passed") is True)
    status = "QUALIFIED" if attempted and attempted == passed and all(r.get("cost_confirmed") for r in records) else "PARTIAL"
    if stopped_reason == "http_refusal" and not passed:
        status = "RATE_LIMITED" if any(r.get("http_status") == 429 for r in records) else "HTTP_REFUSAL"
    if stopped_reason == "budget_guard":
        status = "BUDGET_EXHAUSTED"
    return {
        "schema": "openrouter-paid-qualification-receipt.v1",
        "status": status,
        "model": model,
        "repetitions": args.repetitions,
        "cases_requested": min(args.max_cases, len(fixture["cases"])),
        "attempted": attempted,
        "passed": passed,
        "spent_usd": str(spent),
        "budget_usd": str(budget),
        "stop_reason": stopped_reason,
        "records": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--fixture", default="tests/fixtures/openrouter_paid_qualification_r001.json")
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--max-cases", type=int, default=4)
    parser.add_argument("--max-tokens", type=int, default=768)
    parser.add_argument("--budget-usd", default="1.25")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    receipt = run(args)
    destination = Path(args.output or ("paid-qualification-" + args.model.replace("/", "_") + ".json"))
    destination.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: receipt.get(k) for k in ("status", "model", "attempted", "passed", "spent_usd", "stop_reason")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
