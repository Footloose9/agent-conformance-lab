# Upstream contribution lane

The federation has three different pull-request directions. They are not interchangeable:

1. An external contributor may open a pull request against one of the six Footloose9 repositories. Native repository checks validate that pull request; merge remains subject to the repository's required reviews and checks.
2. RaRa may consume public upstream history and prepare an internal draft pull request in an authorized Footloose9 repository. The existing `upstream_publication.py` implements this direction.
3. A qualified change may move outward from a controlled fork to its upstream repository. This lane is implemented here as an explicit, allowlisted, draft-only contract.

The outbound lane is intentionally narrower than discovery. A public repository being relevant, forked, or technically compatible does not authorize a write to it. The candidate must identify:

- the controlled source repository and the exact source commit;
- the explicitly allowlisted upstream repository and exact upstream base commit;
- the non-default contribution branch;
- the patch digest and changed files;
- every relevant dependency, including repository/workflow dependencies with exact revisions;
- verified rights, a completed security review, an independent review receipt, and successful source-revision dogfood covering both native CI and upstream-compatible tests.

`tools/upstream_contribution.py` produces a content-addressed `upstream-contribution-plan.v1`. It performs no GitHub writes and always emits `draft: true` and `auto_merge: false`. The initial allowlist contains only the real `Footloose9/acpx` fork to `openclaw/acpx` relationship. New upstreams require an explicit allowlist entry; broad discovery never expands write authority.

The workflow validates the planner and retains the resulting report as an artifact. `tools/publish_upstream_draft.py` is the guarded publisher: it accepts exactly one qualified plan, requires the explicit `UPSTREAM_CONTRIBUTION_PUBLISH=1` switch, creates a draft PR with the fork branch as the head and the allowlisted upstream branch as the base, and reads the PR back to verify its identity. The upstream maintainer's review, checks, and merge decision remain external and authoritative. No workflow in this lane auto-merges or silently changes an unrelated repository.
