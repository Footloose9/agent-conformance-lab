# Protocol track

The protocol track reports compatibility with a named, versioned protocol
contract. It is a separate evidence lane from model capability, agent quality,
safety, security, cost, and general interoperability.

## Initial lanes

| Lane | Pinned subject | Current status |
| --- | --- | --- |
| MCP | Official MCP conformance framework at `42652fa94e5797dab97380c765564ecb2d4ccbbe` | R002 hosted synthetic session qualified; third-party/TCK adapter and licensing review remain open |
| A2A | Official A2A TCK at `5e6f37c2d38eb3d7684686243c34d365c83df49b`, with protocol reference `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | Source-pinned; transport and requirement level must be recorded before hosted qualification |
| ACP | Official ACP TCK at `9ac481c8f418471fe53cc3305990cba219f8345c`, tracking ACP spec source `6cfd016a` | Source-reviewed; hosted TCK qualification not run; historical/migration lane remains separate and non-canonical |

## R001 bounded implementation

The first executable MCP increment is documented in [MCP interoperability R001](MCP_INTEROPERABILITY_R001.md). It validates the JSON-RPC initialize envelope, constructs the initialized notification and tools/list/tools/call requests, and parses initialize/tools-list responses. Its adapter remains network-disabled by default and does not establish full MCP conformance.

R002 extends this into a qualified hosted synthetic session in [MCP hosted session R002](MCP_HOSTED_SESSION_R002.md). The GitHub-hosted run exercised initialize, initialized notification, tools/list, and tools/call over loopback HTTP/JSON, induced a transient initialization failure, required retry/recovery, falsified the no-retry path, and validated the restored session. This is adapter/lifecycle evidence only; third-party server interoperability, full MCP/TCK conformance, ACP, and A2A remain unqualified.

## Required run dimensions

Every future protocol run must record:

- exact protocol specification revision;
- exact TCK/conformance-suite revision;
- role or implementation side under test;
- transport and endpoint policy;
- required versus optional/extension scenarios;
- expected-failure baseline and unexpected failures separately;
- credentials and network policy;
- typed run result and normalized trace references.

MCP's current conformance documentation distinguishes dated specification
revisions, client/server roles, requirement sets, and expected failures. A2A's
TCK documentation distinguishes transport bindings and RFC 2119 requirement
levels. The adapter manifests preserve those distinctions rather than reducing
them to a single pass/fail or universal score.

## Side-effect boundary

Protocol adapters are proposed and manual-opt-in. No live endpoint, production
credential, signing capability, external mutation, or publication action is
authorized by the manifest. A future runner must enforce the declared policy
independently and must preserve refusals, timeouts, expected failures, and
unexpected regressions.

## ACP treatment

ACP remains a historical and compatibility/migration record. It can be evaluated
through its own pinned adapter and compared only within its declared cohort. It
does not become a hidden prerequisite for MCP or A2A, and MCP/A2A results must
not be presented as ACP results.
