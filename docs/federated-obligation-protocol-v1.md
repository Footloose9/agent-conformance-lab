# Federated obligation protocol v1

Status: normative engineering target; operational acceptance requires native evidence. This supersedes the temporary RaRa exclusion and conflicting orchestration guidance. Scope: Footloose9/agent-conformance-lab, acpx, hyperfabric-evolution, pro-se-legal-assistant, scientia-universalis, clawmas-repository-archaeologist. Preserve competition submission history. Public Integrity App is the incumbent authenticated transport; no additional inference authorization is implied.

## Identity and admission

An obligation is a canonical content-addressed record of destination, effect handler, substantive inputs and required predicates. Exclude timestamps, run IDs, ledger commit metadata and unrelated receipts. Evidence package identity is canonical closure content; immutable retrieval coordinates are provenance, not semantic identity. Persist obligation and original retrieval coordinates before requesting execution. Never use workflow concurrency as durable admission. An execution attempt is repository/run/attempt, not an obligation.

## Lifecycle

Discovered -> admitted -> eligible -> dispatched -> executing -> fulfilled, interrupted or ineligible. Interrupted obligations remain recoverable from original inputs. Supersession requires an explicit successor identity and reconciliation of outstanding effects; advancing main alone is insufficient. State derives from append-only evidence; no silent deletion or rebinding. Time is informational, not a work eligibility predicate.

## Effects and evidence

Handlers: native engineering, RaRa advisory, source promotion, upstream reconciliation. Each declares required effects and proof predicates. A successful workflow is only an observation. Fulfillment requires exact effect evidence, authenticated source, obligation/package binding and independent verification. Persist evidence before acknowledging completion. Receiver replay checks permanent completion evidence and actual effect identity; failed attempts never suppress recovery. Preserve distinct attempts and effects. A crash between external effect and receipt must reconcile the actual effect before repeating it.

## Delivery and recovery

Public Integrity uses least-privilege existing installation credentials. GitHub-native `repository_dispatch`, `workflow_run` and durable evidence refs are the authoritative transport for this GitHub-only federation. Event admission and delivery are separate. Recover unresolved admitted obligations with original packages; observe active attempts before requesting retries. GitHub pending-job coalescence is not a queue. Receipt-only changes cannot create new work. No arbitrary polling cadence, attempt ceiling or inference expenditure. An externally deployed GitHub App webhook receiver is optional ingress, not a core deployment requirement. Tailscale, a VPN, a relay service and any third-party laptop daemon are outside the core architecture and must not gate native admission or recovery.

## Adversarial acceptance

A01 admission survives pending cancellation; A02 identical closure under unrelated ledger changes yields identical obligation; A03 RaRa receipt feedback creates no new advisory obligation; A04 replay works after artifact expiry; A05 green workflow without effect evidence cannot fulfill; A06 supersession explicitly reconciles outstanding work; A07 active attempts do not spawn duplicate attempts; A08 GitHub-native repository_dispatch demonstrably delivers cross-repository events; A09 all five receivers use common lifecycle semantics; A10 substantive engineering continues concurrently.

## Implementation order

1. Canonical identity and lifecycle reducer with deterministic fixtures.
2. Durable admission before scheduling, integrate incumbent census and dispatch.
3. Shared recovery and permanent effect evidence for all handlers.
4. GitHub-native replay using verified permanent evidence.
5. Optional external ingress may be added only for a demonstrated requirement and must not gate the GitHub-native path.
6. Concurrent substantive development: conformance, ACPX reliability, ledger mechanics, legal evidence, structural discovery, RaRa restoration.

Acceptance is per capability and per repository, with exact native revision, attempt and evidence reference. Source commits alone do not establish operational completion. No local or autonomous inference without explicit owner authorization.
