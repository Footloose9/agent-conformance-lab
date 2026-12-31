"""Project publication evidence without mutating the historical store."""
import json
import re
from pathlib import Path
from tools.reconciliation_store import load_retained, retain

SCHEMAS = {
    "portfolio-rara-patch.v1",
    "portfolio-rara-review-work.v1",
    "portfolio-rara-native-restoration.v1",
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

CLASSIFIER_VERSION = "portfolio-evidence-classifier.v1"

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

def classify(row):
    if row.get("schema") not in SCHEMAS:
        return None
    return {"repository": row.get("repository") or row.get("dispatch", {}).get("repository", ""),
            "links": sorted(set(references(row)))}



def _load_or_quarantine(root, key, quarantine):
    """Load verified evidence; quarantine unavailable chunks deterministically."""
    try:
        return load_retained(root, key)
    except FileNotFoundError as error:
        quarantine[key] = {
            "reason": "missing-evidence-chunk",
            "detail": str(error),
        }
        return None

def revision_index(source, git_root, revision, prefix, previous=None):
    """Build a portable index from a trusted prior index and exact Git tree.

    Caller must supply a previously verified index from the incumbent writer.
    Chunk inventory changes invalidate reuse conservatively.
    """
    import subprocess
    def git(*args):
        return subprocess.check_output(["git", "-C", str(git_root), *args])
    exact = git("rev-parse", revision + "^{commit}").decode().strip()
    tree = git("ls-tree", "-r", "-z", exact, "--", prefix + "/")
    inventory = {}
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        if mode != "100644" or kind != "blob":
            raise ValueError("unexpected evidence tree entry")
        inventory[name.decode()[len(prefix)+1:]] = blob
    # Reuse classifications only when the incumbent index is tied to the exact
    # historical tree and the same classifier version. The evidence branch is
    # the authenticated writer output; the tree comparison prevents an index
    # from being applied to a different source revision.
    prior = {}
    if previous:
        try:
            old_revision = previous["revision"]
            git("merge-base", "--is-ancestor", old_revision, exact)
            old_tree = git("ls-tree", "-r", "-z", old_revision, "--", prefix + "/")
            old_inventory = {}
            for entry in old_tree.split(b"\0"):
                if entry:
                    header, name = entry.split(b"\\t", 1)
                    mode, kind, blob = header.decode().split()
                    if mode != "100644" or kind != "blob":
                        raise ValueError("unexpected prior evidence tree entry")
                    old_inventory[name.decode()[len(prefix)+1:]] = blob
            if previous.get("inventory") != old_inventory:
                raise ValueError("prior inventory mismatch")
            old_expected = {k for k in old_inventory if "/" not in k and k.endswith(".json")}
            entries = previous.get("entries")
            if (previous.get("version") != 1 or
                    previous.get("classifier_version") != CLASSIFIER_VERSION or
                    not isinstance(entries, dict) or set(entries) != old_expected):
                raise ValueError("prior classifier index mismatch")
            if any(value is not None and not isinstance(value, dict)
                   for value in entries.values()):
                raise ValueError("prior classification shape mismatch")
            prior = {
                "version": previous["version"],
                "classifier_version": previous["classifier_version"],
                "revision": old_revision,
                "prefix": prefix,
                "inventory": old_inventory,
                "entries": entries,
            }
        except (KeyError, TypeError, ValueError, subprocess.CalledProcessError):
            pass
    if (prior.get("version") != 1 or
            prior.get("classifier_version") != CLASSIFIER_VERSION or
            prior.get("prefix") != prefix):
        prior = {}
    old_inventory = prior.get("inventory", {})
    chunks_changed = {k:v for k,v in inventory.items() if k.startswith("chunks/")} != {k:v for k,v in old_inventory.items() if k.startswith("chunks/")}
    entries = {}
    source = Path(source)
    actual = {p.name for p in source.glob("*.json")}
    expected = {k for k in inventory if "/" not in k and k.endswith(".json")}
    if actual != expected:
        raise ValueError("evidence inventory mismatch")
    for name in sorted(expected):
        key = name[:-5]
        old = prior.get("entries", {})
        if not chunks_changed and old_inventory.get(name) == inventory[name] and key in old:
            entries[key] = old[key]
        else:
            if git("hash-object", "--", str((source / name).resolve())).decode().strip() != inventory[name]:
                raise ValueError("evidence blob mismatch")
            entries[key] = classify(load_retained(source, key))
    return {"version":1, "classifier_version":CLASSIFIER_VERSION, "revision":exact, "prefix":prefix, "inventory":inventory, "entries":entries}

def build_index(source, quarantine=None):
    candidates = {}
    quarantine = quarantine if quarantine is not None else {}
    for path in sorted(Path(source).glob("*.json")):
        row = _load_or_quarantine(source, path.stem, quarantine)
        if row is not None and row.get("schema") in SCHEMAS:
            candidates[path.stem] = {
                "repository": row.get("repository") or row.get("dispatch", {}).get("repository", ""),
                "links": sorted(set(references(row))),
            }
    return candidates

def project(source, destination, repository, index=None):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve() or destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("projection must be separate from source")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("projection destination must be empty")
    repository = repository.casefold()
    if not re.fullmatch(r"footloose9/[a-z0-9_.-]+", repository):
        raise ValueError("invalid destination")
    quarantine = {}
    if index is None:
        candidates = build_index(source, quarantine)
    else:
        expected = {p.stem for p in source.glob('*.json')}
        if index.get('version') != 1 or set(index['entries']) != expected:
            raise ValueError('index coverage mismatch')
        candidates = {k:v for k,v in index['entries'].items() if v is not None}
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
        # Discovery may quarantine an unreadable record of unknown scope,
        # but a selected root or dependency is part of this exact closure.
        # Missing selected evidence must abort before a package is published.
        row = load_retained(source, key)
        if retain(destination, row) != key:
            raise ValueError("projection identity mismatch")
        copied.add(key)
        pending.extend(k for k in references(row) if k not in copied)
    return {
        "schema": "public-integrity.evidence-projection.v1",
        "repository": repository,
        "roots": sorted(selected),
        "records": sorted(copied),
        "quarantined": [{"key": key, **quarantine[key]} for key in sorted(quarantine)],
    }

if __name__ == "__main__":
    import sys
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("destination")
    parser.add_argument("repository")
    parser.add_argument("--git-root")
    parser.add_argument("--revision")
    parser.add_argument("--prefix", default="portfolio-ledger/census")
    parser.add_argument("--previous-index")
    parser.add_argument("--output-index")
    args = parser.parse_args()
    index = None
    if args.git_root and args.revision:
        previous = json.loads(Path(args.previous_index).read_text()) if args.previous_index else None
        index = revision_index(args.source, args.git_root, args.revision, args.prefix, previous)
    elif args.previous_index or args.output_index or args.git_root or args.revision:
        parser.error("revision indexing requires both --git-root and --revision")
    result = project(args.source, args.destination, args.repository, index)
    if args.output_index:
        from tools.reconciliation_store import canonical
        Path(args.output_index).write_bytes(canonical(index))
    print(json.dumps(result, sort_keys=True))
