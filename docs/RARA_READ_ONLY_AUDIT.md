# RaRa read-only audit

This repository can invoke Repository Archaeologist + Restoration Architect as an optional, manually dispatched maintenance audit. The workflow is deliberately non-blocking: it does not rank models, execute inference, modify this repository, merge branches, delete branches, or apply restoration patches.

## Invocation

Open **Actions → RaRa read-only repository audit → Run workflow** and select a branch of this repository. The default is `main`.

The job:

1. fetches RaRa at the fixed commit `a183caf2abe765e7d7e548665b71a5554d23d79e`;
2. clones this public repository with its branch refs into an isolated runner directory;
3. builds a dossier against the `main` baseline;
4. re-runs the CI gate against the live clone;
5. asserts `source_repository_mutated: false`, `recommendation_only: true`, and disabled auto-merge/auto-delete invariants; and
6. uploads the dossier for human review.

The generated dossier is evidence about the selected repository ref at the time of the run. It is not authority to restore anything. A `needs_review` disposition is an expected finding, not a failure; it means a human must decide whether a branch is unique work, an alternative, or archival content.

## Evidence boundary

The audit uses only public Git history and runs on GitHub-hosted infrastructure. It does not require a local model, Ollama, a laptop-side worker, a credential, or a write permission on the audited repository. The workflow remains separate from the benchmark and agent-execution runtime so the repository stays independently useful.

The RaRa implementation is consumed by commit pin, not by a floating branch. Updating that pin requires an ordinary pull request with a new qualification run.
