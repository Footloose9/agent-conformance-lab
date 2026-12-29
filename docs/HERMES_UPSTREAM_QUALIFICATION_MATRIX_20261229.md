# Hermes upstream qualification matrix — 2026-12-29

This matrix is the durable adoption gate for the Hermes-related work tracked by Agent Conformance Lab. It separates confirmed repository state from recommendations and prevents a passing synthetic fixture from being mistaken for upstream platform qualification.

## Current upstream state

| Upstream item | Confirmed state | Adoption gate |
| --- | --- | --- |
| [Hermes #178515](https://github.com/NousResearch/hermes-agent/pull/178515) — Windows SQLite statement-cache mitigation | Open official PR; current CI, Docker, Nix, and relay workflows pass; native Windows crash remains unconfirmed; P1 | Require an affected native-Windows run, cache-on/cache-off comparison, runtime metadata, and durable unknown-execution recovery evidence |
| [Hermes #178281](https://github.com/NousResearch/hermes-agent/pull/178281) — sandbox context-reference root | Open official PR; current CI, Docker, Nix, and relay workflows pass; an earlier Blacksmith report lists seven failures | Require maintainer classification of the historical Blacksmith failures and confirmation that the mounted-launch-folder exception remains intentional before adoption |
| [Hermes #178630](https://github.com/NousResearch/hermes-agent/pull/178630) — replay saved tool results across interleaved assistant messages | Open official PR at head `f648fc7`; checks remain action_required; live review reproduces the scoped split-receipt fix but finds a conditional read→write composition regression across the next durable flush and second reload that can rewrite mirror ownership, manufacture UNKNOWN states, omit later receipts, or duplicate a final fold; the combined state with #178633 still fails one replay test | Require authorized green CI; both merge orders with #178633; next-flush and second-reload coverage; true user-turn fencing and typed producer provenance; durable receipt preservation; explicit UNKNOWN states; no dropped or duplicated receipts or side effects; ordered terminal replay |
| [Hermes #178633](https://github.com/NousResearch/hermes-agent/pull/178633) — repair assistant-mirror results after an interleaved chat message | Open official PR at head `c933069`; checks remain action_required; when combined with #178630 on main, `test_a_result_stored_after_the_models_own_reply_stays_unpaired` fails (298 passed, 1 failed), leaving the semantics of a saved result after the model's own reply unresolved | Require both merge orders in the combined state; define the real assistant/user-turn fence without text-prefix heuristics; preserve typed producer provenance; retain explicit UNKNOWN for unresolved receipts; and prove no saved result is dropped, duplicated, reordered, or reclassified across reload |
| [Hermes #178604](https://github.com/NousResearch/hermes-agent/pull/178604) — continue cut-off streamed answers | Open official PR; Docker, Nix, and relay checks pass while CI is still running; review identified over-broad whitespace normalization that can hide semantic code changes | Require boundary-only join normalization, preserved internal code whitespace/indentation, exactly-once continuation, and regression coverage for corrected second segments |
| [Hermes #178653](https://github.com/NousResearch/hermes-agent/pull/178653) — mask credentials in smart-approval reviewer prompts | Open official PR at head `a4a3359`; CI, Docker, Nix, and relay checks pass, but live review also verified a P1 shell-assignment false positive (`&name=value` treated as URL parameters), a delimiter-combination credential bypass, short RSA-line leakage, OpenSSH/AWS values containing `/` or `+` leaking, and path-heavy false positives | Require a context-aware corpus contract: mask credential material across PEM/OpenSSH/base64/AWS-like shapes, including short padded final lines and comma/colon URL combinations; do not mask ordinary paths or shell assignments after `&`; keep the executed command byte-for-byte unchanged and the reviewer prompt fully sanitized |
| [Hermes #178632](https://github.com/NousResearch/hermes-agent/pull/178632) — durable compaction_count and declared contracts | Open official PR; Nix, Docker, and relay checks pass, while CI currently fails | Require CI failure classification and restart/reload, rotation, and repeated-rebuild persistence coverage |
| [Hermes #178582](https://github.com/NousResearch/hermes-agent/pull/178582) — centralized compaction admission and overflow verdicts | Open official PR at head `49a116e`; CI, Docker, Nix, and relay checks pass after the earlier overflow-fixture failure was corrected; targeted impacted tests report 3563 passed | Require distinct host-hold/disabled/latch outcomes, bounded 429 handling, session-stamped restart safety, compatibility with older live processes, and coverage across every admission/overflow path before adoption |
| [Hermes #178635](https://github.com/NousResearch/hermes-agent/pull/178635) — proxy token-header and cookie isolation | Open official PR; CI, Docker, Nix, and relay checks pass; query/body token material remains out of scope | Candidate is technically qualified for the stated header/cookie boundary; retain the limitation explicitly |
| [Hermes #178626](https://github.com/NousResearch/hermes-agent/pull/178626) — uncached scope recovery after invalidation | Open official PR; focused regression is reported green, but current repository checks are action_required | Require authorized green CI and confirmation that fresh secrets/policy bind without stale preparation writes |
| [Hermes #178648](https://github.com/NousResearch/hermes-agent/pull/178648) — single classified non-multiplexed SSH probe | Open official PR; Windows-focused regression is reported green, but full repository checks were not completed because the sparse checkout lacks required Python targets/tools | Require one authoritative probe with preserved auth/transport classification, no duplicate startup, and separate coverage for timeout, cancellation, redaction, and ControlMaster reuse |
| [Hermes #178552](https://github.com/NousResearch/hermes-agent/pull/178552) — frame and scan X/search and saved-page reads as untrusted content | Open official PR; CI, Docker, Nix, and relay checks pass, but independent review verified P2 regressions in framed batch-error accounting and length-limited previews | Require source identity and framing preservation through replay/compaction/archive/subagent paths, correct failed-call accounting, useful bounded previews, and known limits not overstated |
| [Hermes #177921](https://github.com/NousResearch/hermes-agent/pull/177921) — compaction reasoning-role cleanup | Open official PR; targeted regression and repository checks were reported green | Require strict-backend rejection, session reload, repeated rebuild, assistant-field preservation, and terminal retry classification |
| [Hermes #21115](https://github.com/NousResearch/hermes-agent/pull/21115) — resumable structured run events | Open, stale structured-run implementation | Compare against the run-stream fixture before adoption; require durable-before-emit, cursor replay, terminal replay, and idempotent approval behavior |
| Self-evolution [#575](https://github.com/NousResearch/hermes-agent-self-evolution/pull/575) | Open routing-transfer audit | Require recorded-model transfer evidence, pinned split, and control comparisons |
| Self-evolution [#581](https://github.com/NousResearch/hermes-agent-self-evolution/pull/581) | Open evidence-exposure correction; contributor confirmed failed browse replies remain gated | Require explicit failed-browse-to-follow-up regression coverage |
| Self-evolution [#590](https://github.com/NousResearch/hermes-agent-self-evolution/pull/590) | Open; current head adds an exclusive directory lock held through optimization and a two-process interruption regression; Tests workflow passes | Confirm maintainer disposition and upstream merge before adoption; the successful workflow qualifies the candidate but does not establish merged state |
| Self-evolution [#593](https://github.com/NousResearch/hermes-agent-self-evolution/pull/593) | Open proof-audit hardening | Require independent kernel-level verification and rejection of stale bindings |
| Paperclip [#193](https://github.com/NousResearch/hermes-paperclip-adapter/pull/193) / [#170](https://github.com/NousResearch/hermes-paperclip-adapter/issues/170) | Open, stale artifact-delivery work | Require artifact receipt, content hash, durable delivery, and completion rejection for local-only files |
| Paperclip [#195](https://github.com/NousResearch/hermes-paperclip-adapter/issues/195) | Open structured per-tool provenance request; Agent Conformance Lab PR #288 is now mentioned there | Require tool-call identity, exact URL, provider-honest status, capture time, raw-response hash, and finding references |

## Merged conformance contracts

The following contracts are on current Agent Conformance Lab `main`:

- [#285](https://github.com/Footloose9/agent-conformance-lab/pull/285): replay, provenance, approval idempotency, and artifact delivery;
- [#288](https://github.com/Footloose9/agent-conformance-lab/pull/288): fetch provenance;
- [#291](https://github.com/Footloose9/agent-conformance-lab/pull/291): provider/model routing and cost reconciliation;
- [#296](https://github.com/Footloose9/agent-conformance-lab/pull/296): self-evolution evaluation integrity;
- [#297](https://github.com/Footloose9/agent-conformance-lab/pull/297): Windows runtime recovery;
- [#298](https://github.com/Footloose9/agent-conformance-lab/pull/298): structured run-stream transport.

All were merged with the repository's profile, governance, and temporal-dogfood workflows passing.

## Operating rule

A synthetic fixture establishes a contract, not upstream conformance. An upstream change becomes adoption-ready only when:

1. the relevant fixture passes against the implementation;
2. platform-specific claims have platform-specific evidence;
3. failed, interrupted, stale, and unresolved states remain explicit;
4. receipts, provenance, and cost accounting reconcile;
5. the change is current with its target branch and its required CI is green.

Until then, the status remains `candidate — qualification pending`, not `verified`.
