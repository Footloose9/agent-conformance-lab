# Provenance Record

This file records the provenance of a public artifact, result, or derived report. It is deliberately separate from authority, correctness, and publication approval.

## Required fields

- Artifact or claim identifier:
- Artifact path or public URL:
- Producing repository:
- Producing commit or release:
- Source repository or document:
- Source revision, release, or observation date:
- License and attribution status:
- Execution command or transformation:
- Environment and relevant dependencies:
- Input artifact digests:
- Output artifact digest:
- Network and credential policy:
- Redaction or aggregation:
- Evidence classification: observed / reproduced / derived / proposed / unknown / contradicted
- Review status:
- Known limitations:
- Counter-evidence or failed reproduction:

## Attestation boundary

Where a generated artifact is distributed, consider using an established provenance format such as SLSA Build Provenance or an in-toto attestation where the build system and trust model support it. Do not describe a local hash, CI run, or Public Integrity observation as a cryptographic attestation unless the relevant trust and verification conditions are actually established.

## Reproducibility boundary

A reproduction claim is bounded by the named source, revision, environment, command, and evaluator. If any of those change, the result is a new observation or requires an explicit compatibility determination.

## Privacy boundary

Do not place credentials, private prompts, private conversations, wallet material, user data, unrestricted endpoint URLs, or unreviewed raw traces in this record.
