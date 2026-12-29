from tools.pr_supersession_reconciler import classify_files


def test_matching_file_blobs_are_already_integrated():
    files = [{"filename": "workflow.yml", "status": "modified", "sha": "abc"}]

    result = classify_files("owner/repo", "main", files, lambda path, ref: "abc")

    assert result["disposition"] == "already_integrated"
    assert result["evidence"][0]["matches"] is True


def test_different_file_blob_remains_active():
    files = [{"filename": "workflow.yml", "status": "modified", "sha": "abc"}]

    result = classify_files("owner/repo", "main", files, lambda path, ref: "def")

    assert result["disposition"] == "active_unique"


def test_removed_file_is_integrated_when_absent_from_main():
    files = [{"filename": "old.txt", "status": "removed", "sha": None}]

    result = classify_files("owner/repo", "main", files, lambda path, ref: None)

    assert result["disposition"] == "already_integrated"


def test_rename_is_inconclusive():
    files = [{"filename": "new.txt", "status": "renamed", "sha": "abc"}]

    result = classify_files("owner/repo", "main", files, lambda path, ref: "abc")

    assert result["disposition"] == "inconclusive"
