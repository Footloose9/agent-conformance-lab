"""Project publication evidence without mutating the historical store."""
import json
import re
from pathlib import Path
from tools.reconciliation_store import load_retained, retain

SCHEMAS = {
    "portfolio-rara-publication-work.v1",
    "portfolio-rara-publication-receipt.v1",
    "portfolio-rara-review-receipt.v1",
    "portfolio-rara-review-failure.v1",
    "portfolio-upstream-review-work.v1",
    "portfolio-upstream-publication.v1",
    "portfolio-upstream-review-receipt.v1",
}
LINKS = {"qualification_digest", "work_digest", "patch_digest",
         "receipt_digest", "publication_work", "publication_receipt",
         "publication", "work"}

def references(value):
    if isinstance(value, dict):
        for k, v in value.items():
            if k in LINKS and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v):
                yield v
            elif isinstance(v, (dict, list)):
                yield from references(v)
    elif isinstance(value, list):
        for item in value:
            yield from references(item)

def build_index(source, index_path=None):
    """Reuse classification for unchanged immutable record files.

    The cache is derived local metadata, not an authorization source.
    Selected payloads are always verified by load_retained.
    """
    import os
    import tempfile
    source = Path(source)
    cache = Path(index_path) if index_path else None
    prior = {}
    if cache and cache.exists():
        try:
            data = json.loads(cache.read_text())
            if data.get("version") == 1 and data.get("source") == str(source.resolve()):
                prior = data["entries"]
        except (ValueError, OSError, KeyError, TypeError):
            prior = {}
    entries, candidates = {}, {}
    for path in sorted(source.glob("*.json")):
        stat = path.stat()
        fingerprint = [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]
        old = prior.get(path.stem, {})
        if old.get("fingerprint") == fingerprint:
            meta = old["metadata"]
        else:
            row = load_retained(source, path.stem)
            meta = None
            if row.get("schema") in SCHEMAS:
                meta = {
                    "repository": row.get("repository") or row.get("dispatch", {}).get("repository", ""),
                    "links": sorted(set(references(row))),
                }
        entries[path.stem] = {"fingerprint": fingerprint, "metadata": meta}
        if meta is not None:
            candidates[path.stem] = meta
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=cache.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump({"version": 1, "source": str(source.resolve()), "entries": entries}, handle, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.replace(temporary, cache)
        finally:
            temporary.unlink(missing_ok=True)
    return candidates

def project(source, destination, repository, index_path=None):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve() or destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("projection must be separate from source")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("projection destination must be empty")
    repository = repository.casefold()
    if not re.fullmatch(r"footloose9/[a-z0-9_.-]+", repository):
        raise ValueError("invalid destination")
    candidates = build_index(source, index_path)
    selected = {k for k, v in candidates.items()
                if v["repository"].casefold() == repository}
    # Include scope-less failure receipts linked to selected work.
    while True:
        more = {k for k, v in candidates.items()
                if not v["repository"]
                and selected.intersection(v["links"])}
        if more <= selected:
            break
        selected.update(more)
    pending = list(selected)
    copied = set()
    while pending:
        key = pending.pop()
        if key in copied:
            continue
        row = load_retained(source, key)
        if retain(destination, row) != key:
            raise ValueError("projection identity mismatch")
        copied.add(key)
        pending.extend(k for k in references(row) if k not in copied)
    return {"repository": repository, "roots": sorted(selected), "records": sorted(copied)}

if __name__ == "__main__":
    import sys
    print(json.dumps(project(*sys.argv[1:]), sort_keys=True))
