"""Immutable local evidence records; publication is a separate operation."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import sys

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def retain(root,value):
    data=canonical(value)
    digest=hashlib.sha256(data).hexdigest()
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    target=root/(digest+".json")
    if target.exists():
        if target.read_bytes()!=data:
            raise ValueError("existing evidence digest mismatch")
        return digest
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
    return digest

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
