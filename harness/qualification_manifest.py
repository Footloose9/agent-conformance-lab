"""Validation for public adapter qualification declarations.

Qualification manifests describe an adapter and the evidence boundaries under
which it was qualified. They do not approve a provider, model, runtime, or
production deployment.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

from .adapter_contract import AdapterDescriptor
from .provenance import find_secret_paths


_REQUIRED_STRINGS = (
    "qualification_id",
    "qualification_revision",
)
_REQUIRED_ADAPTER_STRINGS = (
    "adapter_id",
    "adapter_revision",
    "transport_family",
)


def _required_string(value: Any, name: str) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        return [f"{name} must be a nonempty string"]
    return []


def validate_qualification_manifest(value: Any) -> list[str]:
    if not isinstance(value, Mapping):
        return ["qualification manifest must be an object"]

    errors: list[str] = []
    for name in _REQUIRED_STRINGS:
        errors.extend(_required_string(value.get(name), name))

    adapter = value.get("adapter")
    if not isinstance(adapter, Mapping):
        errors.append("adapter must be an object")
    else:
        for name in _REQUIRED_ADAPTER_STRINGS:
            errors.extend(_required_string(adapter.get(name), f"adapter.{name}"))
        capabilities = adapter.get("capabilities")
        if not isinstance(capabilities, list) or not capabilities:
            errors.append("adapter.capabilities must be a nonempty array")
        else:
            seen: set[str] = set()
            for index, capability in enumerate(capabilities):
                errors.extend(
                    _required_string(capability, f"adapter.capabilities[{index}]")
                )
                if isinstance(capability, str):
                    if capability in seen:
                        errors.append(
                            f"adapter.capabilities[{index}] is duplicated: {capability}"
                        )
                    seen.add(capability)

        for name in ("execution_policy", "provenance"):
            if not isinstance(adapter.get(name), Mapping):
                errors.append(f"adapter.{name} must be an object")

    limitations = value.get("limitations")
    if not isinstance(limitations, list) or not limitations:
        errors.append("limitations must be a nonempty array")
    elif any(not isinstance(item, str) or not item.strip() for item in limitations):
        errors.append("limitations must contain nonempty strings")

    suite = value.get("qualification_suite")
    if not isinstance(suite, Mapping):
        errors.append("qualification_suite must be an object")
    else:
        for name in ("suite_id", "suite_revision", "mode"):
            errors.extend(_required_string(suite.get(name), f"qualification_suite.{name}"))
        if not isinstance(suite.get("network_access"), bool):
            errors.append("qualification_suite.network_access must be boolean")

    secret_paths = find_secret_paths(value)
    if secret_paths:
        errors.append(
            "credential-like qualification fields are not permitted: "
            + ", ".join(secret_paths)
        )

    try:
        json.dumps(value)
    except (TypeError, ValueError):
        errors.append("qualification manifest must be JSON-serializable")

    return errors


def validate_descriptor_match(
    manifest: Mapping[str, Any],
    descriptor: AdapterDescriptor,
) -> list[str]:
    errors = validate_qualification_manifest(manifest)
    if errors:
        return errors
    if not isinstance(descriptor, AdapterDescriptor):
        return ["descriptor must be an AdapterDescriptor"]

    declared = manifest["adapter"]
    for name in _REQUIRED_ADAPTER_STRINGS:
        if declared[name] != getattr(descriptor, name):
            errors.append(f"adapter.{name} does not match descriptor")
    if tuple(declared["capabilities"]) != tuple(descriptor.capabilities):
        errors.append("adapter.capabilities does not match descriptor")
    for name in ("execution_policy", "provenance"):
        if dict(declared[name]) != dict(getattr(descriptor, name)):
            errors.append(f"adapter.{name} does not match descriptor")
    return errors
