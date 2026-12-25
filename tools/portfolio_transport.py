"""Fetch public issue evidence and construct a deterministic request."""
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen
from portfolio_request import PORTFOLIO, build


def fetch(repository, issue):
    repository = repository.lower()
    if repository not in PORTFOLIO or type(issue) is not int or issue <= 0:
        raise ValueError("invalid request identity")
    def get(path):
        request = Request("https://api.github.com/repos/" + repository + path,
                          headers={"Accept": "application/vnd.github+json",
                                   "User-Agent": "portfolio-inference"})
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    metadata = get("")
    if metadata.get("private") is not False or metadata.get("visibility") != "public":
        raise ValueError("repository is not public")
    if metadata.get("full_name", "").lower() != repository:
        raise ValueError("repository identity mismatch")
    source = get("/issues/" + str(issue))
    if source.get("number") != issue or "pull_request" in source:
        raise ValueError("issue identity mismatch")
    return build(repository, issue, source["body"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("issue", type=int)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    key, packet = fetch(args.repository, args.issue)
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
