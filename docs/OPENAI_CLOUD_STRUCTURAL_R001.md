# OpenAI Cloud Structural Evaluation R001

This is a manual, single-model cloud-evaluation lane for the existing Scientia
challenge. It is deliberately separate from R001 and R002:

- R001 is the deterministic reference workload.
- R002 qualifies the official MCP SDK adapter.
- This lane evaluates one explicitly selected OpenAI cloud model through the
  same neutral challenge and unchanged independent evaluator.

It is not a leaderboard, model ranking, or production qualification.

## Execution policy

- GitHub-hosted runner only.
- No local inference.
- No automatic schedule.
- No model comparison.
- Requires a repository secret named `OPENAI_API_KEY`.
- Uses the Responses API and structured output.
- Sends only the synthetic Scientia challenge.
- Stores sanitized evidence; raw prompts and raw model output are excluded.
- A missing key fails before any API request is sent.

The model input is selected at manual dispatch time. The workflow default is
`gpt-6.2-sol`; change it only when an explicitly authorized evaluation calls
for another model. Grant-credit consumption is therefore deliberate and
traceable rather than implicit.

## Acceptance sequence

1. Fetch the exact Scientia challenge revision.
2. Require the cloud API secret.
3. Ask the selected model for the complete bounded candidate set.
4. Submit the model result to the unchanged independent evaluator.
5. Require rejection of deliberate false uniqueness.
6. Require restored acceptance.
7. Validate and upload sanitized typed result and normalized trace evidence.

## Boundary

A successful run establishes only that the selected cloud model produced an
accepted result for this bounded challenge under this exact prompt and
configuration. It does not establish general mathematical reasoning,
interoperability, safety, production readiness, or superiority to another
model.


## Fail-closed qualification evidence

The first hosted dispatch was intentionally attempted after the workflow was merged, using the explicit model input `gpt-6.2-sol`:

| Evidence | Identifier |
| --- | --- |
| Workflow run | [51695394708](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51695394708) |
| Job | 159803709975 |
| Result | Failed at the authorization gate |
| API request | Not sent |
| Credit consumption | None |

GitHub Actions confirmed that `OPENAI_API_KEY` was absent. The challenge fetch, model request, evaluator, and artifact-upload steps were skipped. This confirms the fail-closed behavior and leaves the cloud lane pending repository-secret configuration; it is not a model-evaluation result.
