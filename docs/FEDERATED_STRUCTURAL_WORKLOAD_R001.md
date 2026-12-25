# Federated Interoperability R001: structural reconstruction

This workload is the first practical cross-repository integration between
Scientia Universalis and the Agent Conformance Lab. Scientia publishes a
versioned structural challenge; the Lab fetches that exact revision, presents
the challenge through a neutral adapter boundary, invokes a deterministic
reference agent, and applies an independently implemented evaluator.

The workload is intentionally narrow. It demonstrates evidence exchange and
evaluator independence. It does not establish MCP, ACP, A2A, third-party
compatibility, model performance, production readiness, or equivalence with
historical R018 behavior.

## Pinned inputs

| Input | Pin |
| --- | --- |
| Scientia challenge repository | `Footloose9/scientia-universalis` |
| Scientia challenge revision | `192786ee033079eb567ff8035ffda3b4ae3c0ab6` |
| Challenge path | `challenges/federated-structural-r001.json` |
| Agent | `tools/federated_structural_reference_agent.py`, revision `r1` |
| Evaluator | `tools/federated_structural_evaluator.py`, revision `r1` |
| Execution | GitHub-hosted Ubuntu runner; Python standard library only |

## Workload sequence

1. The adapter obtains the challenge from the pinned Scientia commit and verifies
   the checkout revision.
2. The deterministic reference agent enumerates the bounded candidate set.
3. The independent evaluator recomputes the candidate set using a separate
   implementation and checks identity, revision, status, cardinality, and exact
   candidate equality.
4. A deliberately faulty candidate is submitted. The evaluator must reject it.
5. The unmodified producer is rerun. The evaluator must accept it.
6. Typed run-result and redaction-first trace artifacts preserve source
   provenance, replay inputs, outcomes, and the absence of side effects.

## Acceptance conditions

- The two repositories exchange a versioned specification and exact source
  revision.
- The producer can be replaced without changing the evaluator contract.
- The evaluator detects an incorrect candidate set and unsupported uniqueness.
- The restored run is accepted after the negative control.
- No model inference, local execution, credentials, paid calls, or external
  result data are used.
- The result remains scoped to this deterministic fixture and does not become a
  ranking or universal conformance claim.

## Known limits

The initial adapter is file-based and transport-neutral. It does not qualify a
live MCP, ACP, ACPX, or A2A session. It also does not test ambiguous external
effects because the reference agent is explicitly side-effect-free. Those are
separate follow-on workstreams.


## Hosted execution evidence

The manual GitHub-hosted run completed successfully:

| Evidence | Identifier |
| --- | --- |
| Workflow run | [51692571124](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51692571124) |
| Job | `159794331468` |
| Agent Lab commit | `9d81127438b9166ec238903546e7cfe49b2777bc` |
| Scientia source revision | `192786ee033079eb567ff8035ffda3b4ae3c0ab6` |
| Artifact | [federated-structural-r001-evidence](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51692571124/artifacts/17810768311) |
| Artifact digest | `sha256:480e0bde8750b9ceaaf760fd371f296f74cf000c369dc4ed28273ec6aa88ddf5` |

Observed results:

- exact Scientia checkout and challenge-file assertion passed;
- baseline candidate set was accepted;
- deliberate negative control was rejected;
- restored candidate set was accepted;
- typed run-result validation passed;
- normalized trace validation passed;
- artifact upload completed with eight evidence files.

This run qualifies the bounded federated workload at the stated deterministic scope. It does not qualify a live protocol, a third-party implementation, a model, or production deployment.


## Retained hosted execution evidence

The workflow retention was extended from seven to thirty days in PR #109. A fresh manual run against the merged maintenance commit completed successfully:

| Evidence | Identifier |
| --- | --- |
| Workflow run | [51694785581](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51694785581) |
| Job | 159801688375 |
| Agent Lab commit | 06d73ddc522f61d9b69901363962e7baabcd527e |
| Artifact | [federated-structural-r001-evidence](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51694785581/artifacts/17811538667) |
| Artifact digest | sha256:e12606a31c76144da989ce62eef5014175d4febf5ce3ff87fec404dc2a944986 |
| Artifact expiration | 2027-01-24T00:33:51Z |

The hosted job completed the exact-source checkout, deterministic workload, typed-result validation, normalized-trace validation, and artifact upload steps successfully. This is an evidence-preservation rerun; it does not expand the workload's qualification scope.
