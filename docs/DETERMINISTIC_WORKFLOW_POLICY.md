# Deterministic workflow policy

The public federation treats workflow action references as supply-chain inputs.
Every third-party `uses:` reference must resolve to a 40-character commit SHA.
Local reusable workflows remain allowed. Docker actions must use a
`sha256:` digest.

The central audit reads the active and auxiliary repositories from
`registry/federation-manifest-v1.json`, verifies that each is public, and
checks every workflow on its default branch. For the control-plane repository,
the audit uses the commit under review. A mutable tag is therefore a
deterministic-integrity failure, not a warning.

When an action is intentionally upgraded, resolve the release tag to its
official commit SHA, update the reference, run the audit and the normal
repository checks, and obtain independent review before merge. The audit
does not grant merge authority and does not change downstream repositories.
