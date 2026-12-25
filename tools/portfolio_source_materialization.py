"""Materialize a revision-bound model proposal without executing generated code."""
import json
import re
import subprocess
import sys
from pathlib import Path

def materialize(proposal, checkout):
    base = proposal["base"]
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("invalid base")
    def git(*args, **kwargs):
        return subprocess.check_output(["git", "-C", str(checkout), *args], **kwargs)
    if git("rev-parse", "HEAD").decode().strip() != base:
        raise ValueError("stale base")
    if git("status", "--porcelain"):
        raise ValueError("dirty checkout")
    patch = proposal["patch"].encode()
    git("apply", "--check", "--index", "-", input=patch)
    git("apply", "--index", "-", input=patch)
    paths = git("diff", "--cached", "--no-renames", "--name-only", "-z").decode().split("\0")
    paths = [p for p in paths if p]
    if not paths or any(not p.startswith(("tools/", "tests/", "src/", "docs/")) for p in paths):
        git("reset", "--hard", base)
        raise ValueError("proposal outside source scope")
    # Reject special file modes and inspect both sides of every change.
    raw = git("diff", "--cached", "--no-renames", "--raw", "-z").split(b"\0")
    for header in raw[0:-1:2]:
        modes = header.split()[:2]
        if len(modes) != 2 or any(m.lstrip(b":") not in (b"000000", b"100644", b"100755") for m in modes):
            git("reset", "--hard", base)
            raise ValueError("unsupported source file mode")
    return {"base": base, "tree": git("write-tree").decode().strip(), "paths": paths, "status": "materialized", "regression_verified": False}

if __name__ == "__main__":
    print(json.dumps(materialize(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])), sort_keys=True))
