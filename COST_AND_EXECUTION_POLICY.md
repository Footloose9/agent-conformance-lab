# Public GitHub Actions execution and cost policy

This repository is public and uses **standard GitHub-hosted** runners. Under GitHub's current published policy, those runs are free and unlimited for public repositories. Sources:

- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- https://docs.github.com/en/actions/concepts/billing-and-usage

**Do not configure larger billed runners, paid third-party CI, cloud service accounts, self-hosted machines, or credentials.** Public visibility does not license paid runners. The workflow remains manual-only, limited to one concurrent run with a ten-minute timeout and short artifact retention. Anyone can inspect the workflow and public run logs, so log only synthetic or public test data.

A failed test is evidence, not a reason to disable security controls or modify production accounts. Run history, test outputs, and upstream code changes must be independently verified. The project owner can change or disable Actions at any time. The initial scoped workflow is not a full production Gateway test.

## Scoped ACPX extended validation

The existing manual `.github/workflows/acpx-disjoint-r030.yml` review job may use a maximum of 25 minutes for its pinned mixed-version build, full upstream check and single-worker mutation gate. The historical [R035 run 44424741666](https://github.com/Footloose9/agent-conformance-lab/actions/runs/44424741666) succeeded with a job duration of 14 minutes 27 seconds (job 135226547710), exceeding the original ten-minute default. This exception does not change the default for other workflows or authorize automatic dispatch, paid runners, credentials, production access, or additional concurrent runs. Retain read-only contents permissions, the standard public runner and seven-day evidence retention. No new run is authorized by this documentation alone.
