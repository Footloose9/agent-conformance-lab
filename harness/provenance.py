"""Neutral provenance validation for imported benchmark evidence.

This module performs no network access or source retrieval. It validates only
the provenance supplied by an authorized caller.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Mapping

_SECRET_FIELD = re.compile(
    r"(?:^|\.)(?:secret|token|password|credential|access[_-]?token|"
    r"refresh[_-]?token|api[_-]?key|private[_-]?key)$",
    re.IGNORECASE,
)
_REQUIRED_FIELDS = ("source", "source_revision", "observed_at", "classification")


@dataclass(frozen=True)
class Provenance:
    source: str
    source_revision: str
    observed_at: str
    classification: str
    method: str = ""
    limitations: tuple[str, ...] = ()
    extra: Mapping[str, Any] = field(default_factory=dict)

    def as_mapping(self) -> dict[str, Any]:
        value = {
            "source": self.source,
            "source_revision": self.source_revision,
            "observed_at": self.observed_at,
            "classification": self.classification,
            "method": self.method,
            "limitations": list(self.limitations),
        }
        value.update(dict(self.extra))
        return value


def _secret_paths(value: Any, path: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(value, Mapping):
        for key, nested in value.items():
            key_path = f"{path}.{key}" if path else str(key)
            if _SECRET_FIELD.search(key_path):
                found.append(key_path)
            found.extend(_secret_paths(nested, key_path))
    elif isinstance(value, (list, tuple)):
        for index, nested in enumerate(value):
            found.extend(_secret_paths(nested, f"{path}[{index}]"))
    return found


def validate_provenance(provenance: Mapping[str, Any] | Provenance) -> list[str]:
    value = provenance.as_mapping() if isinstance(provenance, Provenance) else provenance
    errors: list[str] = []

    if not isinstance(value, Mapping):
        return ["provenance must be a mapping"]

    for field_name in _REQUIRED_FIELDS:
        item = value.get(field_name)
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{field_name} must be a nonempty string")

    secret_paths = _secret_paths(value)
    if secret_paths:
        errors.append("credential-like fields are not permitted: " + ", ".join(secret_paths))

    try:
        json.dumps(value)
    except (TypeError, ValueError) as error:
        errors.append(f"provenance must be JSON-serializable: {type(error).__name__}")

    return errors
