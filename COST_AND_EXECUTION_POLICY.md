# Public GitHub Actions execution and cost policy

This repository is public and uses **standard GitHub-hosted** runners. Under GitHub's current published policy, those runs are free and unlimited for public repositories. Sources:

- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- https://docs.github.com/en/actions/concepts/billing-and-usage

**Do not configure larger billed runners, paid third-party CI, cloud service accounts, self-hosted machines, or credentials.** Public visibility does not license paid runners. Workflows remain manual-only and subject to existing concurrency and short artifact-retention controls. Let productive work finish naturally; elapsed time is evidence for resource planning, not a reason by itself to terminate a job. Do not introduce arbitrary job-duration ceilings. Anyone can inspect the workflow and public run logs, so log only synthetic or public test data.

A failed test is evidence, not a reason to disable security controls or modify production accounts. Run history, test outputs, and upstream code changes must be independently verified. The project owner can change or disable Actions at any time. The initial scoped workflow is not a full production Gateway test.

## Workload-driven execution and failure handling

A job should run to completion, an actual failure, demonstrated resource or security constraint, or authorized cancellation. Retain justified protocol deadlines and test-specific safeguards that detect failed handshakes, deadlocks or cleanup failures; do not confuse them with arbitrary whole-job caps. Respect external platform limits and use existing resumable or separable work when required, without weakening verification or introducing paid infrastructure. GitHub-hosted jobs have a platform maximum of six hours; omitting a job timeout uses the platform default, not unlimited execution. See https://docs.github.com/en/actions/reference/limits and https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idtimeout-minutes.

The historical [ACPX R035 run 44424741666](https://github.com/Footloose9/agent-conformance-lab/actions/runs/44424741666) completed in 14 minutes 27 seconds (job 135226547710), demonstrating why the former ten-minute general limit was unsuitable. Remove the proposed 25-minute job ceiling from `.github/workflows/acpx-disjoint-r030.yml` and retain all test logic, manual dispatch, existing concurrency, permissions, standard runner and evidence retention. Evaluate other existing workflow caps against actual workload requirements before changing them. No new run or additional spending is authorized by this policy alone.
