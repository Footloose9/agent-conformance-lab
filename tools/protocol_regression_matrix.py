"""Validate comparison evidence without equating missing coverage with success."""
import re

def qualify(row):
    for field in ("baseline_revision", "candidate_revision", "tck_revision"):
        if not re.fullmatch(r"[0-9a-f]{40}", row.get(field, "")):
            raise ValueError("invalid revision: " + field)
    for field in ("transport", "version", "behavior"):
        if not isinstance(row.get(field), str) or not row[field].strip():
            raise ValueError("missing scope: " + field)
    if not all(row.get(k) for k in ("baseline_requirement", "candidate_requirement", "tck_assertion")):
        return "UNKNOWN"
    outcomes = (row.get("baseline_outcome"), row.get("candidate_outcome"))
    if any(x not in ("pass", "fail") for x in outcomes):
        return "UNKNOWN"
    if not all(row.get(k) for k in ("baseline_execution_evidence", "candidate_execution_evidence")):
        return "UNKNOWN"
    if outcomes == ("pass", "fail"):
        return "REGRESSION"
    if outcomes == ("fail", "pass"):
        return "IMPROVEMENT"
    return "PASS" if outcomes == ("pass", "pass") else "FAIL"
