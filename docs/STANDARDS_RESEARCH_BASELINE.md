# Standards Research Baseline

Reviewed: 2026-12-20

This record identifies primary standards and platform guidance that inform the suite scaffolding. It is a research baseline, not a certification checklist. Versions and recommendations must be rechecked when the suite adopts them.

## Repository governance and security

- GitHub repository best practices: https://docs.github.com/en/enterprise-cloud@latest/repositories/creating-and-managing-repositories/best-practices-for-repositories
- GitHub protected branches and rulesets: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches
- GitHub CODEOWNERS: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
- GitHub dependency review: https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review
- GitHub secure workflow use: https://docs.github.com/en/actions/reference/security/secure-use
- GitHub community health files: https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file

Adopted interpretation:

- use SECURITY.md, secret scanning, push protection, dependency review, code scanning, and protected branches where available;
- protect workflow and governance files through CODEOWNERS where practical;
- keep workflow permissions least-privileged and avoid privileged pull-request patterns for untrusted code;
- treat GitHub community-profile completion as useful hygiene, not proof of software quality.

## Licensing and attribution

- REUSE Specification: https://reuse.software/spec/
- SPDX License List: https://spdx.org/licenses/
- GitHub citation files: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files

Adopted interpretation:

- declare a license before presenting a repository as reusable open source;
- use SPDX expressions and file-level attribution where practical;
- preserve upstream notices and distinguish source reuse from benchmark-data redistribution;
- add CITATION.cff for research and software citation.

## Provenance and supply chain

- SLSA Build Provenance v1.2: https://slsa.dev/spec/v1.2/build-provenance
- SLSA Provenance overview: https://slsa.dev/spec/v1.2/provenance
- NIST SSDF SP 800-218: https://csrc.nist.gov/Pubs/sp/800/218/Final
- OpenSSF Scorecard: https://github.com/ossf/scorecard

Adopted interpretation:

- record source, revision, build inputs, builder, command, environment, and output digests;
- use SLSA or in-toto attestations when the build and trust model genuinely support them;
- use SSDF as a development-practice vocabulary;
- use Scorecard findings as scoped heuristics, not as a universal security or quality grade.

## Telemetry and evaluation traces

- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- OpenTelemetry Weaver: https://github.com/open-telemetry/weaver

Adopted interpretation:

- normalize model, agent, tool, evaluator, and resource events where the available boundary exposes them;
- retain opaque or sensitive content externally or redacted;
- do not infer lifecycle events that the framework does not actually expose;
- use semantic validation rather than a model judge to decide whether telemetry follows a declared schema.

## Evaluation ecosystem

The suite will use adapters or catalog references for specialist projects rather than copying them into the neutral core:

- lm-evaluation-harness: https://github.com/EleutherAI/lm-evaluation-harness
- lighteval: https://github.com/huggingface/lighteval
- Inspect AI: https://github.com/UKGovernmentBEIS/inspect_ai
- BrowserGym: https://github.com/ServiceNow/BrowserGym
- SWE-bench: https://github.com/SWE-bench/SWE-bench
- Harbor: https://github.com/harbor-framework/harbor
- Terminal-Bench: https://github.com/harbor-framework/terminal-bench
- BFCL: https://github.com/ShishirPatil/gorilla
- ToolSandbox: https://github.com/apple/ToolSandbox
- AgentDojo: https://github.com/ethz-spylab/agentdojo
- Garak: https://github.com/NVIDIA/garak

For every proposed adapter, record license, data terms, source revision, maintenance state, reproducibility, security posture, resource requirements, and whether the source permits code/data redistribution.

## Decision log

- The suite is federated rather than monolithic.
- The neutral core has no canonical provider, model family, runtime, API, or protocol.
- Public Integrity is evidence and hygiene, not authority or correctness certification.
- Scorecards are cohort-specific and must expose failures, uncertainty, and evaluator identity.
- External source reuse begins with cataloging and provenance, not copying.
- Research claims remain bounded by the exact source, revision, environment, evaluator, and run.
