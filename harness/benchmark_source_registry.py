"""Neutral, local-only registry primitives for benchmark sources.

The registry records declared source identity and evidence metadata. It never
retrieves a URL, evaluates a benchmark, resolves a license, or endorses a
source. Source kinds and evidence statuses are open descriptive values so new
benchmark systems can be added without changing the core.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from .provenance import find_secret_paths

SOURCE_CATALOG_SCHEMA = "agent-conformance-lab.benchmark-source-catalog.v1"


@dataclass(frozen=True)
class BenchmarkSource:
    """A pinned benchmark, result source, harness, or evidence collection."""

    source_id: str
    source_revision: str
    title: str
    source_kind: str
    source_refs: tuple[str, ...]
    license: str | None = None
    scope: Mapping[str, Any] = field(default_factory=dict)
    evidence_status: str = "UNKNOWN"
    limitations: tuple[str, ...] = ()
    extension: Mapping[str, Any] = field(default_factory=dict)

    def as_mapping(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "source_revision": self.source_revision,
            "title": self.title,
            "source_kind": self.source_kind,
            "source_refs": list(self.source_refs),
            "license": self.license,
            "scope": dict(self.scope),
            "evidence_status": self.evidence_status,
            "limitations": list(self.limitations),
            "extension": dict(self.extension),
        }


def _required_string(value: Any, name: str) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        return [f"{name} must be a nonempty string"]
    return []


def validate_benchmark_source(
    value: BenchmarkSource | Mapping[str, Any],
) -> list[str]:
    """Validate declared source metadata without contacting the source."""

    source = value.as_mapping() if isinstance(value, BenchmarkSource) else value
    if not isinstance(source, Mapping):
        return ["benchmark source must be a mapping"]

    errors: list[str] = []
    for name in (
        "source_id",
        "source_revision",
        "title",
        "source_kind",
        "evidence_status",
    ):
        errors.extend(_required_string(source.get(name), name))

    source_refs = source.get("source_refs")
    if not isinstance(source_refs, (list, tuple)) or not source_refs:
        errors.append("source_refs must be a nonempty sequence")
    else:
        for index, item in enumerate(source_refs):
            errors.extend(_required_string(item, f"source_refs[{index}]"))

    license_value = source.get("license")
    if license_value is not None and not isinstance(license_value, str):
        errors.append("license must be a string or null")

    for name in ("scope", "extension"):
        if not isinstance(source.get(name, {}), Mapping):
            errors.append(f"{name} must be a mapping")

    limitations = source.get("limitations", [])
    if not isinstance(limitations, (list, tuple)) or any(
        not isinstance(item, str) for item in limitations
    ):
        errors.append("limitations must be a sequence of strings")

    secret_paths = find_secret_paths(source)
    if secret_paths:
        errors.append(
            "credential-like fields are not permitted: " + ", ".join(secret_paths)
        )

    try:
        json.dumps(source)
    except (TypeError, ValueError) as error:
        errors.append(
            f"benchmark source must be JSON-serializable: {type(error).__name__}"
        )

    return errors


def validate_source_catalog(value: Mapping[str, Any]) -> list[str]:
    """Validate a complete catalog document without retrieving its references."""

    if not isinstance(value, Mapping):
        return ["benchmark source catalog must be a mapping"]

    errors: list[str] = []
    if value.get("schema_version") != SOURCE_CATALOG_SCHEMA:
        errors.append("schema_version is unsupported")

    sources = value.get("sources")
    if not isinstance(sources, list):
        errors.append("sources must be an array")
        return errors

    seen: set[tuple[str, str]] = set()
    for index, source in enumerate(sources):
        source_errors = validate_benchmark_source(source)
        errors.extend(f"sources[{index}].{error}" for error in source_errors)
        if isinstance(source, Mapping):
            source_id = source.get("source_id")
            source_revision = source.get("source_revision")
            if isinstance(source_id, str) and isinstance(source_revision, str):
                identity = (source_id, source_revision)
                if identity in seen:
                    errors.append(
                        f"sources[{index}] duplicates source identity: "
                        f"{source_id}@{source_revision}"
                    )
                seen.add(identity)

    secret_paths = find_secret_paths(value)
    if secret_paths:
        errors.append(
            "credential-like fields are not permitted: " + ", ".join(secret_paths)
        )

    try:
        json.dumps(value)
    except (TypeError, ValueError) as error:
        errors.append(
            f"benchmark source catalog must be JSON-serializable: {type(error).__name__}"
        )

    return errors


def _as_source(value: BenchmarkSource | Mapping[str, Any]) -> BenchmarkSource:
    if isinstance(value, BenchmarkSource):
        source = value
    elif isinstance(value, Mapping):
        # Validate the declared mapping before normalization can discard fields.
        errors = validate_benchmark_source(value)
        if errors:
            raise ValueError("; ".join(errors))
        source = BenchmarkSource(
            source_id=value.get("source_id", ""),
            source_revision=value.get("source_revision", ""),
            title=value.get("title", ""),
            source_kind=value.get("source_kind", ""),
            source_refs=tuple(value.get("source_refs", ())),
            license=value.get("license"),
            scope=dict(value.get("scope", {})),
            evidence_status=value.get("evidence_status", "UNKNOWN"),
            limitations=tuple(value.get("limitations", ())),
            extension=dict(value.get("extension", {})),
        )
    else:
        raise ValueError("benchmark source must be a BenchmarkSource or mapping")

    errors = validate_benchmark_source(source)
    if errors:
        raise ValueError("; ".join(errors))
    return source


class BenchmarkSourceRegistry:
    """Registry keyed by exact source identity and revision.

    The registry performs no network or filesystem access. It can be populated
    from a committed catalog, while persistence and review remain separate
    concerns.
    """

    def __init__(
        self,
        sources: Iterable[BenchmarkSource | Mapping[str, Any]] = (),
    ) -> None:
        self._sources: dict[tuple[str, str], BenchmarkSource] = {}
        self._declared_sources: dict[tuple[str, str], dict[str, Any]] = {}
        self._catalog_metadata: dict[str, Any] = {}
        for source in sources:
            self.register(source)

    def register(
        self,
        source: BenchmarkSource | Mapping[str, Any],
    ) -> BenchmarkSource:
        normalized = _as_source(source)
        identity = (normalized.source_id, normalized.source_revision)
        if identity in self._sources:
            raise ValueError(
                "benchmark source identity is already registered: "
                f"{normalized.source_id}@{normalized.source_revision}"
            )
        self._declared_sources[identity] = deepcopy(
            dict(source) if isinstance(source, Mapping) else source.as_mapping()
        )
        self._sources[identity] = normalized
        return normalized

    def get(self, source_id: str, source_revision: str) -> BenchmarkSource | None:
        return self._sources.get((source_id, source_revision))

    def __len__(self) -> int:
        return len(self._sources)

    def __iter__(self) -> Iterator[BenchmarkSource]:
        return iter(self._sources.values())

    def as_mappings(self) -> list[dict[str, Any]]:
        # Preserve declared fields (including future evidence classifications)
        # and the distinction between an absent and a defaulted field.
        return deepcopy(list(self._declared_sources.values()))

    def as_catalog(self) -> dict[str, Any]:
        return {
            **deepcopy(self._catalog_metadata),
            "schema_version": SOURCE_CATALOG_SCHEMA,
            "sources": self.as_mappings(),
        }

    @classmethod
    def from_catalog(cls, value: Mapping[str, Any]) -> BenchmarkSourceRegistry:
        errors = validate_source_catalog(value)
        if errors:
            raise ValueError("; ".join(errors))
        registry = cls(value["sources"])
        registry._catalog_metadata = deepcopy({
            key: item for key, item in value.items()
            if key not in {"schema_version", "sources"}
        })
        return registry


def load_source_catalog(path: str | Path) -> BenchmarkSourceRegistry:
    """Load and validate a committed local catalog; never fetches references."""

    catalog_path = Path(path)
    try:
        value = json.loads(catalog_path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"cannot read source catalog: {type(error).__name__}") from error
    except json.JSONDecodeError as error:
        raise ValueError("source catalog is not valid JSON") from error

    return BenchmarkSourceRegistry.from_catalog(value)
