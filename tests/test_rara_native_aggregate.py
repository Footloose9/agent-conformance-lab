import json
from pathlib import Path

from tools.integration_census import REPOS
from tools.rara_native_aggregate import aggregate


def _write_receipt(root, repository, status, *, nested=False, identity=None):
    output = root / f"rara-native-restoration-{repository}"
    if nested:
        output = output / "native-output"
    path = output / "rara-restoration-artifacts" / repository
    path.mkdir(parents=True, exist_ok=True)
    (path / "receipt.json").write_text(
        json.dumps({"repository": identity or f"footloose9/{repository}", "status": status})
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


def test_aggregate_accepts_downloaded_artifact_root(tmp_path):
    native = tmp_path / "native"
    for repository in REPOS:
        _write_receipt(native, repository, "success")
    summary = tmp_path / "summary.json"
    assert aggregate(tmp_path / "base", native, tmp_path / "evidence",
                     tmp_path / "artifacts", summary) == 0
    assert json.loads(summary.read_text())["complete"] is True
    for repository in REPOS:
        assert (tmp_path / "artifacts" / repository / "receipt.json").is_file()


def test_aggregate_accepts_legacy_nested_layout(tmp_path):
    native = tmp_path / "native"
    for repository in REPOS:
        _write_receipt(native, repository, "success", nested=True)
    summary = tmp_path / "summary.json"
    assert aggregate(tmp_path / "base", native, tmp_path / "evidence",
                     tmp_path / "artifacts", summary) == 0


def test_aggregate_rejects_ambiguous_layout(tmp_path):
    native = tmp_path / "native"
    for repository in REPOS:
        _write_receipt(native, repository, "success")
    _write_receipt(native, REPOS[0], "success", nested=True)
    summary = tmp_path / "summary.json"
    assert aggregate(tmp_path / "base", native, tmp_path / "evidence",
                     tmp_path / "artifacts", summary) == 1
    assert json.loads(summary.read_text())["failed"] == [
        {"repository": REPOS[0], "error": "ambiguous_receipt_layout"}
    ]


def test_aggregate_rejects_wrong_repository(tmp_path):
    native = tmp_path / "native"
    for repository in REPOS:
        _write_receipt(native, repository, "success")
    _write_receipt(native, REPOS[0], "success", identity="footloose9/unrelated")
    summary = tmp_path / "summary.json"
    assert aggregate(tmp_path / "base", native, tmp_path / "evidence",
                     tmp_path / "artifacts", summary) == 1
    assert json.loads(summary.read_text())["failed"] == [
        {"repository": REPOS[0], "error": "receipt_repository_mismatch"}
    ]
