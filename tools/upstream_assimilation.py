"""Trial an upstream merge in a disposable clone; never mutate the source."""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from tools.integration_census import REPOS

COMMAND_TIMEOUT_SECONDS = 30

def trial(repository, upstream, base, revision, output):
    if repository.lower() not in {"footloose9/" + r for r in REPOS}:
        raise ValueError("destination outside portfolio")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", upstream):
        raise ValueError("invalid upstream")
    if not all(re.fullmatch("[0-9a-f]{40}", x) for x in (base, revision)):
        raise ValueError("full revision required")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        def git(*args, check=True):
            try:
                return subprocess.run(
                    ["git", "-C", tmp, *args],
                    check=check,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=COMMAND_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired as exc:
                raise TimeoutError(
                    "bounded upstream git command exceeded "
                    f"{COMMAND_TIMEOUT_SECONDS}s"
                ) from exc
        git("init")
        git("fetch", "--no-tags", "https://github.com/" + repository + ".git", base)
        git("checkout", "--detach", base)
        git("fetch", "--no-tags", "https://github.com/" + upstream + ".git", revision)
        if git("merge-base", "--is-ancestor", revision, base, check=False).returncode == 0:
            receipt = {"schema": "portfolio-upstream-trial.v1", "repository": repository, "upstream": upstream, "base": base, "revision": revision, "status": "already_integrated", "regression_verified": False}
            (output / "receipt.json").write_text(json.dumps(receipt, sort_keys=True) + "\n")
            return receipt
        result = git("-c", "user.name=RaRa", "-c", "user.email=rara@example.invalid",
                     "merge", "--no-commit", "--no-ff", revision, check=False)
        conflicts = git("diff", "--name-only", "--diff-filter=U").stdout.decode().splitlines()
        receipt = {"schema": "portfolio-upstream-trial.v1", "repository": repository,
                   "upstream": upstream, "base": base, "revision": revision,
                   "status": "clean" if result.returncode == 0 else "conflict" if conflicts else "failed",
                   "conflicts": conflicts, "returncode": result.returncode,
                   "regression_verified": False}
        (output / "merge.log").write_bytes(result.stdout + result.stderr)
        if result.returncode == 0:
            receipt["tree"] = git("write-tree").stdout.decode().strip()
            (output / "merge.patch").write_bytes(git("diff", "--cached", "--binary").stdout)
        else:
            (output / "conflicts.diff").write_bytes(git("diff", "--cc").stdout)
            (output / "unmerged.txt").write_bytes(git("ls-files", "-u").stdout)
        (output / "receipt.json").write_text(json.dumps(receipt, sort_keys=True) + "\n")
        return receipt

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repository", "upstream", "base", "revision", "output"):
        parser.add_argument(name)
    args = parser.parse_args()
    print(json.dumps(trial(**vars(args)), sort_keys=True))
