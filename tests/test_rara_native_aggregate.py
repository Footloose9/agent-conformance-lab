import json
from pathlib import Path

from tools.integration_census import REPOS
from tools.rara_native_aggregate import aggregate


def _write_receipt(root, repository, status):
    path = (
        root
        / f"rara-native-restoration-{repository}"
        / "native-output"
        / "rara-restoration-artifacts"
        / repository
    )
    path.mkdir(parents=True)
    (path / "receipt.json").write_text(
        json.dumps({"repository": f"footloose9/{repository}", "status": status})
    )


def test_aggregate_requires_every_repository(tmp_path):
    native = tmp_path / "native"
    for repository in REPOS[:-1]:
        _write_receipt(native, repository, "success")

    summary = tmp_path / "summary.json"
    result = aggregate(
        tmp_path / "base",
        native,
        tmp_path / "evidence",
        tmp_path / "artifacts",
        summary,
    )

    assert result == 1
    payload = json.loads(summary.read_text())
    assert payload["complete"] is False
    assert REPOS[-1] in payload["missing"]


def test_aggregate_fails_on_repository_receipt_failure(tmp_path):
    native = tmp_path / "native"
    for repository in REPOS:
        _write_receipt(native, repository, "success")
    _write_receipt(native, REPOS[0], "failed")

    summary = tmp_path / "summary.json"
    result = aggregate(
        tmp_path / "base",
        native,
        tmp_path / "evidence",
        tmp_path / "artifacts",
        summary,
    )

    assert result == 1
    payload = json.loads(summary.read_text())
    assert payload["complete"] is False
    assert payload["failed"][0]["repository"] == REPOS[0]
