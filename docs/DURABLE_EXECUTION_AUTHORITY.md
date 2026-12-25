# Durable execution authority

The SQLite reservation implementation is a single-database reference, not a distributed authority. GitHub caches and artifacts are not locks or authoritative mutable ledgers.

## Hosted execution contract

A production adapter must persist the request identity, provider/model/configuration binding, authorized scope, maximum exposure and exclusive claim before invoking a provider. The durable authority must reject stale or concurrent writes atomically. All paid dispatchers must use the same authority for a shared budget.

A crash after claim is an uncertain outcome, not permission to retry. Reconcile against provider receipts or explicit operator disposition. Missing cost is unknown, never zero. Provider-reported costs are observations, not independently authenticated billing. An estimate is not a provider-enforced ceiling.

## Deployment options

A transactional remote ledger or a serialized GitHub dispatcher with durable compare-and-swap state may implement this contract. For the GitHub option, a claim must be committed and successfully pushed against the expected remote revision before invocation. A failed push prohibits invocation. Workflow concurrency alone is insufficient; all writers must honor the same protocol. Financial values must not be persisted in public Git history.

No paid production adoption is qualified until persistence, competing claims, crash recovery, stale state rejection, budget enforcement and private accounting are demonstrated. Free-only workloads may continue independently under verified zero-price routing without paid fallback.

## Acceptance

Test two independent workers competing for the same request and shared allowance, process loss before and after claim, unavailable authority, conflicting settlement and unknown provider cost. Preserve evidence of each result. Do not infer production qualification from the local SQLite tests.
