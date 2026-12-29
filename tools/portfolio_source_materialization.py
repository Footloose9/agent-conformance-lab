"""Materialize a revision-bound model proposal without executing generated code."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

def materialize(proposal, checkout):
    base = proposal["base"]
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("invalid base")
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    def git(*args, index=None, quarantine=None, **kwargs):
        e = dict(env)
        if index is not None:
            e["GIT_INDEX_FILE"] = str(index)
        if quarantine is not None:
            e["GIT_OBJECT_DIRECTORY"] = str(quarantine)
            e["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = str(objects)
        return subprocess.check_output(["git", "-C", str(checkout), "-c", "core.hooksPath="+os.devnull, *args], env=e, **kwargs)
    if git("rev-parse", "HEAD").decode().strip() != base:
        raise ValueError("stale base")
    if any(row.startswith(b"160000 ") for row in git("ls-tree","-r","-z",base).split(b"\0")):
        raise ValueError("submodule checkout requires separate qualification")
    # Inspect effective keys before status or checkout can use a conversion driver.
    keys = git("config", "--includes", "--null", "--name-only", "--list").split(b"\0")
    if any(key.startswith(b"filter.") for key in keys):
        raise ValueError("conversion filters require separate qualification")
    sparse = subprocess.run(["git", "-C", str(checkout), "config", "--bool", "--get", "core.sparseCheckout"], env=env, capture_output=True, check=False)
    if sparse.returncode not in (0, 1) or sparse.stdout.strip() == b"true":
        raise ValueError("sparse checkout requires separate qualification")
    if git("status", "--porcelain", "--ignore-submodules=all"):
        raise ValueError("dirty checkout")
    objects = Path(os.fsdecode(git("rev-parse", "--path-format=absolute", "--git-path", "objects").strip()))
    patch = proposal["patch"].encode()
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp)/"index"
        quarantine = Path(tmp)/"objects"
        quarantine.mkdir()
        git("read-tree",base,index=index,quarantine=quarantine)
        git("apply","--cached","--recount","-",index=index,quarantine=quarantine,input=patch)
        tree = git("write-tree",index=index,quarantine=quarantine).decode().strip()
        paths = [p for p in git("diff-tree","-r","--no-renames","--name-only","-z",base,tree,quarantine=quarantine).decode().split("\0") if p]
        allowed_prefixes = ("tools/","tests/","src/","docs/")
        allowed_exact = {".github/workflows/portfolio-app-dispatch.yml", ".github/workflows/integration-census.yml"}
        if not paths or any(not (p.startswith(allowed_prefixes) or p in allowed_exact) for p in paths):
            raise ValueError("proposal outside source scope")
        raw = git("diff-tree","-r","--no-renames","--raw","-z",base,tree,quarantine=quarantine).split(b"\0")
        for header in raw[0:-1:2]:
            modes = header.split()[:2]
            if len(modes)!=2 or any(m.lstrip(b":") not in (b"000000",b"100644",b"100755") for m in modes):
                raise ValueError("unsupported source file mode")
        # Promote only objects reachable from the approved tree, not intermediate patch objects.
        reachable = git("rev-list","--objects","--no-object-names",tree,quarantine=quarantine).splitlines()
        for oid in reachable:
            name = oid.decode("ascii")
            source = quarantine/name[:2]/name[2:]
            if source.is_file():
                kind = git("cat-file","-t",name,quarantine=quarantine).decode().strip()
                data = git("cat-file",kind,name,quarantine=quarantine)
                if git("hash-object","-w","-t",kind,"--stdin",input=data).strip() != oid:
                    raise ValueError("promoted object identity mismatch")
        git("read-tree","-m","-u",base,tree)
        if git("write-tree").decode().strip()!=tree:
            raise ValueError("materialized tree mismatch")
    return {"base":base,"tree":tree,"paths":paths,"status":"materialized","regression_verified":False}

if __name__ == "__main__":
    print(json.dumps(materialize(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])), sort_keys=True))
