"""Shared strict JSON primitives for offline aggregate-format probes."""
from __future__ import annotations
import json
import math
import re
from typing import Any
from .import_results import ResultImportError

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}")


def _object(value: Any, label: str) -> dict:
    if not isinstance(value, dict):
        raise ResultImportError(f"{label} must be an object")
    return value


def _identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ResultImportError(f"{label} must be a bounded identifier")
    return value


def _integer(value: Any, label: str) -> int:
    if type(value) is not int or value < 0:
        raise ResultImportError(f"{label} must be a nonnegative integer")
    return value


def _number(value: Any, label: str) -> float | int:
    if type(value) not in (float, int):
        raise ResultImportError(f"{label} must be a finite number")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ResultImportError(f"{label} must be a finite number")
    return value


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ResultImportError("duplicate JSON object member")
        result[key] = value
    return result


def _constant(_: str) -> None:
    raise ResultImportError("nonfinite JSON constant")


def parse_aggregate(raw: bytes) -> dict:
    if not isinstance(raw, bytes):
        raise ResultImportError("aggregate must be supplied as bytes")
    try:
        value = json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise ResultImportError("invalid aggregate JSON") from error
    return _object(value, "aggregate")
