#!/usr/bin/env python3
"""Run a bounded read-only federation evidence reconstruction benchmark."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError

try:
    from tools.run_openrouter_paid_qualification_r001 import (
        decimal_price,
        estimated_cost,
        provider_max_price,
        request_json,
        validate_model,
    )
except ModuleNotFoundError:
    from run_openrouter_paid_qualification_r001 import (
        decimal_price,
        estimated_cost,
        provider_max_price,
        request_json,
        validate_model,
    )

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "federated_readonly_inference_r001.json"


def load_snapshot(fixture: dict) -> tuple[str, str]:
    files = {}
    for relative in fixture["snapshot_files"]:
        path = ROOT / relative
        files[relative] = path.read_text(encoding="utf-8")
    canonical = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    snapshot_sha256 = hashlib.sha256(canonical).hexdigest()
    rendered = "\n\n".join(
        f"--- BEGIN {relative} ---\n{content}\n--- END {relative} ---"
        for relative, content in files.items()
    )
    return rendered, snapshot_sha256


def structured_request(model: dict, prompt: str, case: dict, key: str, max_tokens: int) -> tuple[dict, dict]:
    body = {
        "model": model["id"],
        "messages": [
            {
                "role": "system",
                "content": "Return only JSON matching the supplied schema. Use only the supplied evidence snapshot.",
            },
            {"role": "user", "content": prompt},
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
    return parsed, {
        "response_id": result.get("id"),
        "returned_model": result.get("model"),
        "finish_reason": choice.get("finish_reason"),
        "usage": result.get("usage") or {},
        "elapsed_ms": elapsed_ms,
    }


def run(args: argparse.Namespace) -> dict:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is unavailable")
    fixture = json.loads(Path(args.fixture).read_text(encoding="utf-8"))
    if fixture.get("schema") != "federated-readonly-inference-fixture.v1":
        raise ValueError("unexpected fixture schema")
    snapshot, snapshot_sha256 = load_snapshot(fixture)

    catalog = request_json("/models", key)
    matches = [entry for entry in catalog.get("data", []) if entry.get("id") == args.model]
    if len(matches) != 1:
        return {
            "schema": "federated-readonly-inference-receipt.v1",
            "status": "MODEL_UNAVAILABLE",
            "model": args.model,
            "snapshot_sha256": snapshot_sha256,
        }
    model = validate_model(matches[0], args.model)

    budget = Decimal(str(args.budget_usd))
    spent = Decimal("0")
    records = []
    stopped_reason = None
    for case in fixture["cases"]:
        prompt = case["prompt"] + "\n\nEVIDENCE SNAPSHOT:\n" + snapshot
        estimated = estimated_cost(prompt, args.max_tokens, model)
        if spent + estimated > budget:
            stopped_reason = "budget_guard"
            break
        record = {"case_id": case["id"], "expected": case["expected"]}
        try:
            observed, metadata = structured_request(model, prompt, case, key, args.max_tokens)
            record.update(metadata)
            record["observed"] = observed
            record["passed"] = metadata.get("finish_reason") == "stop" and observed == case["expected"]
            usage_cost = (metadata.get("usage") or {}).get("cost")
            if usage_cost is None:
                record["cost_confirmed"] = False
            else:
                cost = decimal_price(usage_cost)
                spent += cost
                record["cost"] = str(cost)
                record["cost_confirmed"] = True
        except HTTPError as exc:
            record.update({"status": "HTTP_REFUSAL", "http_status": exc.code, "passed": False})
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

    attempted = len(records)
    passed = sum(1 for record in records if record.get("passed") is True)
    status = "QUALIFIED" if attempted and attempted == passed and all(
        record.get("cost_confirmed") for record in records
    ) else "PARTIAL"
    if stopped_reason == "http_refusal":
        status = "RATE_LIMITED" if any(record.get("http_status") == 429 for record in records) else "HTTP_REFUSAL"
    if stopped_reason == "budget_guard":
        status = "BUDGET_EXHAUSTED"
    return {
        "schema": "federated-readonly-inference-receipt.v1",
        "status": status,
        "model": model,
        "snapshot_files": fixture["snapshot_files"],
        "snapshot_sha256": snapshot_sha256,
        "cases_requested": len(fixture["cases"]),
        "attempted": attempted,
        "passed": passed,
        "spent_usd": str(spent),
        "budget_usd": str(budget),
        "repository_mutation": False,
        "records": records,
        "stop_reason": stopped_reason,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--fixture", default=str(DEFAULT_FIXTURE))
    parser.add_argument("--max-tokens", type=int, default=768)
    parser.add_argument("--budget-usd", default="0.10")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    receipt = run(args)
    destination = Path(args.output or ("federated-readonly-" + args.model.replace("/", "_") + ".json"))
    destination.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: receipt.get(k) for k in ("status", "model", "attempted", "passed", "spent_usd", "snapshot_sha256")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
