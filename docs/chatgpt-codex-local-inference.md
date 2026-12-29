# Local ChatGPT-backed inference lane

The repository has two deliberately separate inference routes:

- The hosted OpenAI lane uses `OPENAI_API_KEY` and the Personal API organization.
- The Launchpad lane uses the locally authenticated Codex CLI and the ChatGPT workspace entitlement.

The local lane never reads `OPENAI_API_KEY`, never creates a Platform API key, and never treats the ChatGPT session as a normal API credential. It is therefore suitable for workspace-backed inference when the Platform API grant is unavailable.

## Run

From the repository root on The_Launchpad, with Codex already logged in:

```powershell
python tools/run_chatgpt_codex_structural_r001.py \
  --challenge path/to/federated-structural-r001.json \
  --scientia-revision <exact-scientia-commit> \
  --model gpt-5.6-luna \
  --output artifacts/chatgpt-codex-structural-r001
```

The adapter invokes Codex with high reasoning effort, read-only sandboxing, an explicit JSON schema, and an empty stdin stream so the non-interactive process cannot hang waiting for input. It then runs the repository-owned deterministic evaluator, negative control, and restoration checks.

The generated evidence is sanitized. Raw prompts, raw model output, credentials, local paths, and Codex session identifiers are excluded.

## Federation boundary

GitHub-hosted Actions cannot consume a local ChatGPT session. The existing hosted workflow remains the separate API-backed fallback. A Launchpad worker or other trusted local runner must invoke this adapter and then hand the sanitized evidence to the federation's normal publication/reconciliation path.

This separation is intentional:

```text
ChatGPT subscription -> local Codex session -> deterministic evaluator -> sanitized evidence
Personal API key     -> hosted Responses API -> deterministic evaluator -> sanitized evidence
```
