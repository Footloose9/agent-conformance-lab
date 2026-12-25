# Federated MCP Workload R002

R002 executes the R001 Scientia structural challenge through the official
Python MCP SDK as the client adapter. The semantic evaluator is unchanged from
R001. This isolates whether the execution mechanism can change without changing
the workload's meaning.

## Pinned implementation

| Input | Pin |
| --- | --- |
| Scientia challenge | `Footloose9/scientia-universalis@192786ee033079eb567ff8035ffda3b4ae3c0ab6` |
| MCP SDK release | `mcp==2.4.1` |
| MCP SDK source commit | `8472c8a24364fe3015cae5948de5f58904edd708` |
| MCP SDK wheel SHA-256 | `172d0b4eca9ec477363d66482792d4f94fffed40d63983403bf4ed9d179f0681` |
| Execution | GitHub-hosted Ubuntu; Python 3.12; no local inference |

The SDK is an independently maintained official implementation. The peer is
still a repository-owned loopback fixture, so this is not third-party server
compatibility or full MCP conformance.

## Qualification sequence

1. Fetch and verify the exact Scientia challenge revision.
2. Install and verify the pinned SDK wheel.
3. Use the SDK's Streamable HTTP client and `ClientSession` to initialize,
   discover the structural tool, and call it.
4. Recover from one deliberate transient initialization failure.
5. Submit the SDK result to the unchanged independent evaluator.
6. Submit a deliberately incorrect result and require rejection.
7. Restore the SDK result and require acceptance.
8. Validate and upload typed result and normalized trace artifacts.

## Acceptance boundary

A successful run establishes:

- the official SDK client can execute this bounded workload against the
  repository's synthetic MCP peer;
- the R001 semantic result remains unchanged;
- the existing independent evaluator detects a deliberate incorrect result;
- the lifecycle recovery path is recorded and replayable.

It does not establish:

- compatibility with an independently maintained MCP server;
- third-party MCP compatibility;
- complete MCP conformance;
- duplicate-effect prevention for side-effecting tools;
- production readiness.

The next MCP increment should replace the repository-owned peer with an
independently maintained MCP server implementation or compatibility fixture.


## Hosted execution evidence

The manual GitHub-hosted run completed successfully:

| Evidence | Identifier |
| --- | --- |
| Workflow run | [51693833415](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51693833415) |
| Job | `159798548090` |
| Agent Lab commit | `3ebb0c81ba0c56412bb3115163bcd33dfc9c70aa` |
| Scientia source revision | `192786ee033079eb567ff8035ffda3b4ae3c0ab6` |
| Artifact | [federated-mcp-r002-evidence](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51693833415/artifacts/17812395653) |
| Artifact digest | `sha256:a10f67e49359784dda8b616afdbd592574cfc6710651157b374bd9b685b46661` |

Observed results:

- exact Scientia checkout passed;
- official `mcp==2.4.1` wheel hash verification passed;
- SDK initialization recovered after one deliberate transient failure;
- tool discovery and execution passed;
- semantic equivalence with R001 was observed;
- the unchanged independent evaluator rejected the negative control;
- the restored result was accepted;
- typed result and normalized trace validation passed.

This qualifies the official SDK client against the repository-owned loopback peer at the stated scope. It does not qualify an independently maintained MCP server, complete MCP conformance, duplicate-effect prevention, or production readiness.
