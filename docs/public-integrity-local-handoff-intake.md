# Public Integrity local handoff intake

The Public Integrity receiver now has an optional authenticated intake route:

`POST /local-inference/handoff`

It accepts only the sanitized
`agent-conformance-lab.local-inference-federation-handoff.v1` envelope emitted
by the Launchpad bridge. The request must carry an HMAC-SHA256 signature in
`X-Public-Integrity-Signature`, using the deployed
`PUBLIC_INTEGRITY_HANDOFF_SECRET`.

The intake validates:

- the handoff schema and `launchpad-local-codex` authority;
- pending publication state;
- excluded raw output and credentials;
- absence of GitHub writes;
- the completed local receipt and its digest;
- the pinned Scientia Universalis source identity.

Accepted handoffs enter a separate durable local-handoff inbox; they are not
eligible for the GitHub workflow dispatcher. Duplicate semantic admission is
idempotent; conflicting content is rejected. The intake does not publish,
dispatch, promote, or merge. Existing GitHub webhook behavior is unchanged, and
the new route returns service-unavailable until its dedicated secret is
configured.

Deployment must provide the dedicated secret through the existing service
configuration. It must not be committed to the repository or copied into the
local inference job. The $40 OpenAI Platform grant remains unrelated fallback
capacity and is not used by this intake.
