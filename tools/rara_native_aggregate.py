"""Aggregate isolated native RaRa restoration artifacts into one durable gate."""
import argparse
import json
import shutil
import sys
from pathlib import Path

from tools.integration_census import REPOS
from tools.reconciliation_store import import_retained


def aggregate(base, native_root, evidence, artifacts, summary):
    base = Path(base)
    native_root = Path(native_root)
    evidence = Path(evidence)
    artifacts = Path(artifacts)
    summary = Path(summary)
    evidence.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)

    base_evidence = base / "reconciliation-evidence"
    if base_evidence.is_dir():
        import_retained(base_evidence, evidence)

    base_artifacts = base / "rara-restoration-artifacts"
    if base_artifacts.is_dir():
        for source in sorted(base_artifacts.iterdir()):
            if source.is_dir():
                shutil.copytree(source, artifacts / source.name, dirs_exist_ok=True)

    missing = []
    failed = []
    imported = []
    for repo in REPOS:
        # upload-artifact strips the uploaded directory's common root;
        # retain compatibility with the older, explicitly nested layout.
        artifact_root = native_root / f"rara-native-restoration-{repo}"
        outputs = (artifact_root, artifact_root / "native-output")
        receipts = [
            output / "rara-restoration-artifacts" / repo / "receipt.json"
            for output in outputs
            if (output / "rara-restoration-artifacts" / repo / "receipt.json").is_file()
        ]
        if not receipts:
            missing.append(repo)
            continue
        if len(receipts) != 1:
            failed.append({"repository": repo, "error": "ambiguous_receipt_layout"})
            continue

        receipt = json.loads(receipts[0].read_text())
        if receipt.get("repository") != f"footloose9/{repo}":
            failed.append({"repository": repo, "error": "receipt_repository_mismatch"})
            continue
        if receipt.get("status") != "success":
            failed.append({"repository": repo, "receipt": receipt})

        output = receipts[0].parent.parent.parent
        source_evidence = output / "reconciliation-evidence"
        if source_evidence.is_dir():
            imported.append(import_retained(source_evidence, evidence))

        source_artifacts = output / "rara-restoration-artifacts" / repo
        if source_artifacts.is_dir():
            shutil.copytree(source_artifacts, artifacts / repo, dirs_exist_ok=True)

    result = {
        "schema": "portfolio-rara-native-restoration-aggregate.v1",
        "repositories": list(REPOS),
        "missing": missing,
        "failed": failed,
        "imported": imported,
        "complete": not missing and not failed,
    }
    summary.write_text(json.dumps(result, sort_keys=True, indent=2))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("native_root")
    parser.add_argument("evidence")
    parser.add_argument("artifacts")
    parser.add_argument("summary")
    args = parser.parse_args()
    raise SystemExit(aggregate(*vars(args).values()))
