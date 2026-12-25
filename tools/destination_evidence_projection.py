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

def build_index(source):
    candidates = {}
    for path in sorted(Path(source).glob("*.json")):
        row = load_retained(source, path.stem)
        if row.get("schema") in SCHEMAS:
            candidates[path.stem] = {
                "repository": row.get("repository") or row.get("dispatch", {}).get("repository", ""),
                "links": sorted(set(references(row))),
            }
    return candidates

def project(source, destination, repository):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve() or destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("projection must be separate from source")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("projection destination must be empty")
    repository = repository.casefold()
    if not re.fullmatch(r"footloose9/[a-z0-9_.-]+", repository):
        raise ValueError("invalid destination")
    candidates = build_index(source)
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
