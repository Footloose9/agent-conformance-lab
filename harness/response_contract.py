"""Typed response-contract inspection with no repair or extraction.

The inspector performs only the declared JSON-object boundary. It never
extracts fenced JSON, repairs malformed text, executes returned content, or
assigns a capability score. Domain scorers may add a validator for the parsed
object; validator failures remain explicit malformed-observation outcomes.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any


class ResponseContractOutcome(str, Enum):
    """Stable response-boundary outcomes."""

    MISSING = "missing"
    NON_TEXT = "non_text"
    INVALID_JSON = "invalid_json"
    VALID_JSON = "valid_json"
    MALFORMED_OBSERVATION = "malformed_observation"


@dataclass(frozen=True)
class ResponseInspection:
    """One inspected response without retaining the raw response text."""

    outcome: ResponseContractOutcome
    value: dict[str, Any] | None = None
    error: str | None = None
    raw_digest: str | None = None

    @property
    def valid(self) -> bool:
        """Return whether the response satisfied the JSON-object boundary."""

        return self.outcome is ResponseContractOutcome.VALID_JSON

    @property
    def scoreable_boundary(self) -> bool:
        """Alias emphasizing that parsing is not domain scoring."""

        return self.valid


Validator = Callable[[Mapping[str, Any]], str | None]


def _digest(raw: str) -> str:
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def inspect_json_response(
    raw: Any,
    *,
    validate: Validator | None = None,
) -> ResponseInspection:
    """Inspect one response as a JSON object without repairing it.

    The validator may return a human-readable error for a domain-specific
    structural problem. It must not mutate the parsed object. A missing,
    non-text, invalid, or malformed response is never converted into a valid
    observation.
    """

    if raw is None:
        return ResponseInspection(ResponseContractOutcome.MISSING)

    if not isinstance(raw, str):
        return ResponseInspection(
            ResponseContractOutcome.NON_TEXT,
            error="response content must be text",
        )

    digest = _digest(raw)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as error:
        return ResponseInspection(
            ResponseContractOutcome.INVALID_JSON,
            error=str(error),
            raw_digest=digest,
        )

    if not isinstance(parsed, Mapping):
        return ResponseInspection(
            ResponseContractOutcome.MALFORMED_OBSERVATION,
            error="JSON response must be an object",
            raw_digest=digest,
        )

    value = dict(parsed)
    if validate is not None:
        error = validate(value)
        if error is not None:
            return ResponseInspection(
                ResponseContractOutcome.MALFORMED_OBSERVATION,
                error=str(error),
                raw_digest=digest,
            )

    return ResponseInspection(
        ResponseContractOutcome.VALID_JSON,
        value=value,
        raw_digest=digest,
    )
