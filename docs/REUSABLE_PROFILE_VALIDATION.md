# Reusable Profile Validation

The suite provides a reusable GitHub Actions workflow at:

    .github/workflows/validate-profile-reusable.yml

A participating public repository can invoke it without copying the validator:

    name: Validate conformance profile

    on:
      pull_request:
      push:

    jobs:
      profile:
        uses: Footloose9/agent-conformance-lab/.github/workflows/validate-profile-reusable.yml@VALIDATOR_COMMIT_SHA
        with:
          expected_repository: owner/repository
          validator_ref: VALIDATOR_COMMIT_SHA

The caller must contain:

- conformance-profile.json;
- PUBLICATION_STATUS.md.

The validator schema and Python implementation are checked out from the exact validator_ref supplied by the caller. Use a full commit SHA, not a mutable branch or tag, until a reviewed release policy exists.

The reusable workflow grants only contents: read, uses a pinned checkout action, makes no provider calls, uses no credentials, and performs no repository mutation.

This workflow validates declaration integrity and publication hygiene only. It does not certify correctness, security, legal validity, interoperability, authority, or model capability.
