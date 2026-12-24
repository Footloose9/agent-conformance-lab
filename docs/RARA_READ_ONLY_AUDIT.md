# RaRa read-only audit

This repository can invoke Repository Archaeologist + Restoration Architect as an optional, manually dispatched maintenance audit. The workflow is deliberately non-blocking: it does not rank models, execute inference, modify this repository, merge branches, delete branches, or apply restoration patches.

## Invocation

For a direct audit, open **Actions → RaRa read-only repository audit → Run workflow**, enter a public `owner/name` repository and select its branch. The defaults target this repository's `main`.

After this workflow is accepted, another portfolio repository can call the same logic without copying it:

```yaml
jobs:
  rara:
    uses: Footloose9/agent-conformance-lab/.github/workflows/rara-read-only-audit.yml@<immutable-commit-sha>
    with:
      subject_repository: Footloose9/scientia-universalis
      subject_ref: main
```

The caller should grant only `contents: read`. Pin the `uses` reference to a reviewed RaRa workflow commit.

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
