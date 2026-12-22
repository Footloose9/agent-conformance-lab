# Offline A2A qualification fixture

This fixture is the first executable qualification artifact for the Lab's A2A
track. It validates the evidence envelope without contacting an A2A endpoint,
installing the A2A TCK, using credentials, or importing an SDK.

## What it qualifies

The fixture checks that the Lab can preserve:

- the exact A2A protocol and TCK revisions;
- an explicitly declared transport ('grpc', 'json-rpc', or 'http+json');
- RFC 2119 requirement levels ('MUST', 'SHOULD', and 'MAY');
- passing scenarios, expected failures, unexpected failures, and not-run scenarios;
- failure codes and not-run reasons;
- a deterministic summary that distinguishes offline fixture success from protocol conformance.

Run it with:

~~~sh
python -m unittest discover -s tests -p 'test_a2a_qualification_fixture.py' -v
~~~

## Interpretation

'offline_fixture_pass' means that the qualification envelope was internally
valid and contained no unexpected failure. It does not mean that an A2A
implementation passed the TCK.

'protocol_conformance' remains 'not_established', and 'comparable' remains
false. A 'not_run' scenario makes 'run_completeness' 'incomplete'; an
'unexpected_failure' changes the summary to
'offline_fixture_review_required'.

The fixture is pinned to:

- A2A protocol: bdd9c9edfaeb11c33714fee059bd73c65ddda4d9;
- A2A TCK: 5e6f37c2d38eb3d7684686243c34d365c83df49b.

Those pins identify the reviewed contract surfaces. They do not authenticate
the fixture as a TCK execution.

## Boundaries

This artifact does not:

- contact an agent endpoint;
- install or execute the A2A TCK;
- authenticate a server or client;
- evaluate model capability, safety, or agent quality;
- import results or upstream code;
- authorize production credentials, deployment, publication, or external
  mutation.

The next live qualification step must use a separately reviewed sandbox,
explicit transport, endpoint identity, credential policy, expected-failure
baseline, and typed run result.
