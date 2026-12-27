# Portfolio Integrity Manifest

This directory defines the portfolio-wide integrity record for the six active public repositories:

- `Footloose9/agent-conformance-lab`
- `Footloose9/acpx`
- `Footloose9/hyperfabric-evolution`
- `Footloose9/pro-se-legal-assistant`
- `Footloose9/scientia-universalis`
- `Footloose9/clawmas-repository-archaeologist`

## Purpose

The manifest is an evidence-bound snapshot, not a trust score and not a claim that the portfolio is operational, secure, legally qualified, or independently reviewed.

Every observation is tied to:

- the exact default-branch SHA;
- the number of open pull requests;
- the repository auto-merge setting and workflow revision;
- observed workflow runs and their exact head SHA;
- branch-protection visibility;
- separate assurance dimensions.

The status vocabulary is intentionally non-aggregating:

- `PASS`: the stated, bounded condition was observed;
- `FAIL`: the stated condition was observed to fail;
- `HOLD`: a required gate is intentionally unresolved;
- `UNKNOWN`: the available interface or evidence could not establish the condition.

A passing CI run only supports the specific function that the run exercised. It does not transfer to rights, review independence, deployment, or operational claims.

## Review rules

1. Never replace a missing observation with an inferred pass.
2. Never treat an owner-authored AI change as independent human review.
3. Record skipped checks and unavailable APIs explicitly.
4. Bind every check to the source commit and workflow run.
5. Treat changes to workflows, publication logic, evidence schemas, dependencies, rights files, and security controls as human-gated.
6. Preserve previous manifests; a new snapshot does not erase historical uncertainty.

The machine-readable schema is [portfolio-integrity-manifest.schema.json](../portfolio-ledger/portfolio-integrity-manifest.schema.json).