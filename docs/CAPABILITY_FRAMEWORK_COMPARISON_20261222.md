# Capability-framework comparison — 2026-12-22

Status: dated source qualification and routing decision. This record is metadata and source analysis only. It does not install, import, execute, benchmark, rank, or endorse any framework.

## Decision

The Lab should not choose one universal evaluation framework. It should preserve the neutral result, provenance, trace, comparison, and source-registry contracts and use framework-specific adapters or result-import probes.

For the next bounded capability lane:

1. **First candidate: EleutherAI lm-evaluation-harness** — qualify a narrow local or imported-result path first.
2. **Second candidate: Hugging Face lighteval** — retain the existing synthetic aggregate probe and qualify a separate path after the first candidate's contract is stable.
3. **Metadata-only / HOLD: OpenCompass** — retain in the catalog; do not install or import code. Its runtime and dataset surface require a separate rights, resource, and side-effect review.
4. **Metadata-only / historical reference: HELM** — use its methodology and declared result concepts as reference material; do not make it the first execution adapter while upstream is in maintenance mode.

No candidate is adopted as a dependency, and no result from one framework is comparable with another merely because task or metric names appear similar.

## Exact source pins

| Candidate | Exact reviewed revision | Root license observed | Current repository observation |
| --- | --- | --- | --- |
| lm-evaluation-harness | 2b2c5eab4806f2f54d4131289a6eadb01eb50d69 | MIT text in LICENSE.md | Public, active; current repository metadata observed 2026-12-22 |
| lighteval | b97a6533bec22c4184b88526366fdf5d73d502c9 | MIT text in LICENSE | Public, active; README states Windows is completely untested |
| OpenCompass | d29f7fbbb1494466cb057b58c730d6acbc3ac5a1 | Apache-2.0 text in LICENSE | Public, active; broad multi-dataset and multi-backend platform |
| HELM | 63754d05db6f874e41a395880fb573890a13e791 | Apache-2.0 text in LICENSE | Public; README states maintenance mode began 2026-06-01 |

## Evidence by candidate

### lm-evaluation-harness

Reviewed sources:

- [README at the pinned revision](https://github.com/EleutherAI/lm-evaluation-harness/blob/2b2c5eab4806f2f54d4131289a6eadb01eb50d69/README.md)
- [pyproject.toml](https://github.com/EleutherAI/lm-evaluation-harness/blob/2b2c5eab4806f2f54d4131289a6eadb01eb50d69/pyproject.toml)
- [LICENSE.md](https://github.com/EleutherAI/lm-evaluation-harness/blob/2b2c5eab4806f2f54d4131289a6eadb01eb50d69/LICENSE.md)

Observed routing evidence:

- The base package declares Python >=3.10 and a relatively small core dependency set.
- Model backends are optional extras (hf, vllm, API, ONNX and others), which is compatible with a replaceable-adapter boundary.
- The README documents local models, API models, public prompts, task suites and a plugin entry-point path.
- The Lab already has a dependency-free synthetic aggregate-format probe bound to this exact revision.

Qualification limits:

- The MIT root license does not clear task, dataset, prompt, model-weight, or transitive dependency rights.
- The existing probe does not admit real results, execute the framework, or establish score comparability.
- Any adapter must retain exact task, metric/filter, backend, model revision, sample count, evaluator and evidence-class fields.

Disposition: **CANDIDATE / next narrow adapter or import review**.

### lighteval

Reviewed sources:

- [README at the pinned revision](https://github.com/huggingface/lighteval/blob/b97a6533bec22c4184b88526366fdf5d73d502c9/README.md)
- [pyproject.toml](https://github.com/huggingface/lighteval/blob/b97a6533bec22c4184b88526366fdf5d73d502c9/pyproject.toml)
- [LICENSE](https://github.com/huggingface/lighteval/blob/b97a6533bec22c4184b88526366fdf5d73d502c9/LICENSE)

Observed routing evidence:

- The package declares Python >=3.10, MIT licensing, and a broad base dependency set including Transformers, Inspect AI, OpenAI, Accelerate, Hugging Face Hub, Torch, Datasets, NumPy and metric libraries.
- The README explicitly states that Windows is completely untested and that support is currently aimed at macOS/Linux.
- The Lab already has a dependency-free synthetic aggregate-format probe bound to the exact revision.

Qualification limits:

- The root MIT license does not clear task, dataset, model, or transitive dependency rights.
- The heavy base dependency surface and Windows qualification gap make it a poor first direct local-runtime target on an unqualified Windows host.
- The existing probe is a format conversion test, not an execution or result-admission decision.

Disposition: **CANDIDATE / second framework format and adapter review; Windows execution HOLD**.

### OpenCompass

Reviewed sources:

- [README at the pinned revision](https://github.com/open-compass/opencompass/blob/d29f7fbbb1494466cb057b58c730d6acbc3ac5a1/README.md)
- [setup.py](https://github.com/open-compass/opencompass/blob/d29f7fbbb1494466cb057b58c730d6acbc3ac5a1/setup.py)
- [requirements/runtime.txt](https://github.com/open-compass/opencompass/blob/d29f7fbbb1494466cb057b58c730d6acbc3ac5a1/requirements/runtime.txt)
- [LICENSE](https://github.com/open-compass/opencompass/blob/d29f7fbbb1494466cb057b58c730d6acbc3ac5a1/LICENSE)

Observed routing evidence:

- The README describes a broad platform covering 100+ datasets, text and vision-language evaluation, local and API models, multiple inference backends, distributed execution and LLM-as-judge paths.
- The runtime requirements contain a large dependency surface, including a direct Git dependency on rouge_chinese at master, alongside framework, dataset, image, tokenizer and model dependencies.
- The reviewed setup.py defines an install command that invokes nltk.download('punkt'). This is an installation-time network/data side effect and is incompatible with the Lab's default offline/no-implicit-network qualification boundary.
- The Apache-2.0 root text does not clear the individual datasets, prompts, model integrations, transitive packages, or redistribution terms.

Disposition: **LINK/SPEC ONLY; dependency, data-rights and side-effect HOLD**. No installation, source import or live execution is authorized by this record.

### HELM

Reviewed sources:

- [README at the pinned revision](https://github.com/stanford-crfm/helm/blob/63754d05db6f874e41a395880fb573890a13e791/README.md)
- [pyproject.toml](https://github.com/stanford-crfm/helm/blob/63754d05db6f874e41a395880fb573890a13e791/pyproject.toml)
- [LICENSE](https://github.com/stanford-crfm/helm/blob/63754d05db6f874e41a395880fb573890a13e791/LICENSE)

Observed routing evidence:

- The README states that HELM entered maintenance mode on 2026-06-01.
- The framework declares Apache-2.0 at the root and supports broad model/scenario/metric extensions, but its pinned source also carries a large locked and optional dependency surface.
- Maintenance mode makes the exact pinned revision useful for historical methodology and result-schema study, but it weakens the case for making HELM the first moving execution target.

Qualification limits:

- Root Apache-2.0 does not clear scenario, dataset, model-provider or transitive dependency terms.
- A HELM result remains tied to scenario, model adapter, metric, revision, environment and evaluator metadata.
- Maintenance status is an observed upstream state, not a judgment about the framework's historical value.

Disposition: **HISTORICAL/METHODOLOGY REFERENCE; no first-adapter adoption**.

## Cross-framework comparability rule

The following fields remain mandatory before any comparison:

- source framework and exact source revision;
- benchmark/task and task revision;
- model identity and resolved model revision or digest;
- adapter, backend and runtime revisions;
- prompt/system/tool contract;
- decoding and sample policy;
- evaluator, metric definition, direction and version;
- hardware/environment and resource policy;
- failure, timeout, refusal, cancellation and partial-result states;
- evidence classification and raw-input/artifact digest;
- task/data/license status.

Identical task names, metric names, or leaderboard labels do not establish equivalence.

## Next bounded work

The next implementation gate is a dependency-free, synthetic result-format probe for one selected framework path, followed by adversarial tests for:

- missing or ambiguous task identity;
- stale or changed source revision;
- non-scalar or suite-level aggregate values;
- absent standard errors or counts;
- incomplete, cancelled or partially published runs;
- credential-like fields and raw-output leakage;
- cross-framework metric collisions.

Until those tests pass and source/data rights are separately qualified, all four candidates remain metadata or isolated-probe evidence only.
