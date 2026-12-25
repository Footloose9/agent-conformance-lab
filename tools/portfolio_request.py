"""Build a deterministic request envelope from a public GitHub issue."""
import argparse
import hashlib
import json
import re
from pathlib import Path

PORTFOLIO = frozenset("footloose9/"+name for name in (
    "clawmas-repository-archaeologist", "agent-conformance-lab", "acpx",
    "hyperfabric-evolution", "pro-se-legal-assistant", "scientia-universalis"))


def build(repository, issue, excerpt):
    repository = repository.lower()
    if repository not in PORTFOLIO or type(issue) is not int or issue <= 0:
        raise ValueError("invalid portfolio issue identity")
    if not isinstance(excerpt, str) or not excerpt.strip() or len(excerpt) > 6000:
        raise ValueError("invalid public issue excerpt")
    packet = {"task": "architectural_reasoning",
              "approved_for_external_inference": False,
              "evidence": [{"repository": repository, "issue": issue,
                            "public_issue_excerpt": excerpt}],
              "question": "Design a source-bound regression plan; distinguish observed facts from unverified claims."}
    raw = json.dumps(packet, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest(), packet


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository")
    p.add_argument("issue", type=int)
    p.add_argument("excerpt", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    key, packet = build(args.repository, args.issue, args.excerpt.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / (key + ".json")
    if target.exists():
        if json.loads(target.read_text(encoding="utf-8")) != packet:
            raise ValueError("request identity collision")
    else:
        with target.open("x", encoding="utf-8") as stream:
            json.dump(packet, stream, sort_keys=True, indent=2)
    print(key)


if __name__ == "__main__":
    main()
