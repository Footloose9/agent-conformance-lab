# Local Process Adapter

The local-process adapter is an opt-in, provider-neutral transport boundary. It
can invoke a locally installed executable without naming or requiring a model
vendor, API, protocol, runtime, hosting service, language, or hardware class.

## Activation boundary

Construction does not execute a process. Execution is disabled unless the
caller explicitly sets `allow_execution=true`. The adapter:

- accepts an explicit argv sequence, never a shell command string;
- invokes `subprocess.Popen(..., shell=False)`;
- uses an explicit replacement environment and does not inherit the parent
  environment;
- rejects credential-like environment names and request fields;
- requires a declared working directory when one is needed;
- enforces a positive timeout and kills the direct child on timeout;
- rejects captured stdout and stderr above declared byte limits;
- emits only hashes, sizes, exit status, and sanitized lifecycle failures;
- never places raw stdout or stderr in the durable result record;
- exposes the parsed JSON response only as a transient in-memory observation for an authorized scorer;
- carries an explicit `subject` mapping so model/runtime/device identity can be declared without changing the transport.

The byte checks occur after `communicate` has collected the direct child's
streams. They are an output-retention contract, not an operating-system memory
sandbox. The adapter does not claim process-tree containment. A runtime that
requires stronger containment must provide a different adapter or execution
sandbox.

## Wire contract

The child receives one UTF-8 JSON object on stdin:

```json
{
  "run_id": "run-1",
  "manifest": {},
  "task": {}
}
```

The child may emit one UTF-8 JSON value on stdout. A top-level `status`
property may use one of the shared lifecycle values:

```
completed | failed | refused | timed_out | cancelled | invalidated
```

Without a declared status, an exit code of zero is recorded as
`completed`. A nonzero exit code, malformed UTF-8/JSON, unsupported status, or
output-limit violation is recorded as a failure. The adapter does not score the
output; a benchmark evaluator remains responsible for task-level metrics. The
parsed response is transient and is omitted by the append-only result store.
The subject mapping is identity metadata, not a ranking or capability claim.

## Qualification boundary

The adapter tests establish only local process-boundary behavior under the
declared synthetic fixtures. They do not establish model capability, safety of
an arbitrary executable, process-tree isolation, operating-system resource
fairness, or reproducibility across machines.

A concrete adapter may wrap this boundary, but it must retain its own identity,
revision, execution policy, provenance, and failure semantics.
