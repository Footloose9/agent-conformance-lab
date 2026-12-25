"""Immutable local evidence records; publication is a separate operation."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import sys

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def _write(root, name, data):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    target=root/name
    if target.exists():
        if target.read_bytes()!=data:
            raise ValueError("existing evidence digest mismatch")
        return
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as handle:
        temporary=Path(handle.name)
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        try:
            os.link(temporary,target)
        except FileExistsError:
            if target.read_bytes()!=data:
                raise ValueError("concurrent evidence digest mismatch")
        if os.name=="posix":
            fd=os.open(root,os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
    finally:
        temporary.unlink(missing_ok=True)
    return

CHUNK_BYTES = 8 * 1024 * 1024

def retain(root,value):
    data = canonical(value)
    digest = hashlib.sha256(data).hexdigest()
    root = Path(root)
    target = root / (digest + ".json")
    if target.exists():
        if canonical(load_retained(root, digest)) != data:
            raise ValueError("existing evidence digest mismatch")
        return digest
    if len(data) > CHUNK_BYTES:
        chunks = []
        for offset in range(0, len(data), CHUNK_BYTES):
            part = data[offset:offset + CHUNK_BYTES]
            key = hashlib.sha256(part).hexdigest()
            _write(root / "chunks", key, part)
            chunks.append(key)
        data = canonical({"storage": "chunked-evidence-v1", "digest": digest,
                          "size": len(data), "chunks": chunks})
    _write(root, digest + ".json", data)
    return digest

def load_retained(root, digest):
    """Read a content-addressed record and verify its bytes before consumption."""
    if not isinstance(digest, str) or len(digest) != 64 or any(
            c not in "0123456789abcdef" for c in digest):
        raise ValueError("invalid evidence digest")
    data = (Path(root) / (digest + ".json")).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        manifest = json.loads(data)
        if manifest.get("storage") != "chunked-evidence-v1" or manifest.get("digest") != digest:
            raise ValueError("retained evidence digest mismatch")
        parts = []
        for key in manifest["chunks"]:
            if not isinstance(key, str) or len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
                raise ValueError("invalid chunk digest")
            part = (Path(root) / "chunks" / key).read_bytes()
            if hashlib.sha256(part).hexdigest() != key:
                raise ValueError("chunk digest mismatch")
            parts.append(part)
        data = b"".join(parts)
        if len(data) != manifest["size"] or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("reconstructed evidence mismatch")
    value = json.loads(data)
    if canonical(value) != data:
        raise ValueError("noncanonical retained evidence")
    return value


def import_retained(source, destination):
    """Import only absent records; verify existing records before reuse."""
    source, destination = Path(source), Path(destination)
    imported, reused = [], []
    for path in sorted(source.glob("*.json")):
        key = path.stem
        if (destination / path.name).is_file():
            load_retained(destination, key)
            reused.append(key)
            continue
        value = load_retained(source, key)
        if retain(destination, value) != key:
            raise ValueError("import identity mismatch")
        imported.append(key)
    return {"imported": imported, "reused": reused}


def historical_census(root, record_digest):
    """Recover the original census through a verified reconciliation link."""
    record = load_retained(root, record_digest)
    if record.get("schema") != "retained-reconciliation-v1":
        raise ValueError("unexpected reconciliation schema")
    census = load_retained(root, record["census_digest"])
    if census.get("schema") != "integration-census-v1":
        raise ValueError("unexpected census schema")
    if census["complete"] != record["complete"]:
        raise ValueError("historical completeness mismatch")
    return census


def reconcile(root,census,work):
    if census["complete"] != work["census_complete"]:
        raise ValueError("census completeness mismatch")
    evidence=retain(root,census)
    records=[]
    for item in work["work"]:
        identity={k:item.get(k) for k in ("repository","pull_request","head","base","action")}
        records.append({"work_key":hashlib.sha256(canonical(identity)).hexdigest(),"record":item})
    return retain(root,{"schema":"retained-reconciliation-v1","census_digest":evidence,"complete":work["census_complete"],"records":records,"authority":"advisory"})

if __name__=="__main__":
    root,census,work=sys.argv[1:]
    print(reconcile(root,json.loads(Path(census).read_text()),json.loads(Path(work).read_text())))
