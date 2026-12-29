# Launchpad ChatGPT Codex federation bridge

This bridge connects the already-authorized Launchpad worker to the repository
federation without collapsing the separate inference and publication lanes.

## Boundary

The local worker consumes only an explicit, approved, source-pinned job for
Scientia Universalis. It uses the locally authenticated Codex session, which
is backed by the ChatGPT Workspace entitlement. It does not read
OPENAI_API_KEY, and it does not use OpenAI Platform API credits.

The bridge invokes that worker and retains a sanitized completion handoff.
The handoff contains hashes, model metadata, source identity, and the worker's
bounded receipt. Raw model output and credentials are excluded. The bridge
does not write to GitHub, create dispatches, promote evidence, or merge a
change. A later, independently authenticated federation step must validate
and publish any qualified evidence.

## Launchpad invocation

From the repository checkout on The_Launchpad:

```powershell
python tools/run_chatgpt_codex_federation_bridge.py `
  --queue "$env:LOCAL_INFERENCE_QUEUE" `
  --state "$env:LOCAL_INFERENCE_STATE" `
  --output "$env:LOCAL_INFERENCE_OUTPUT" `
  --handoff "$env:LOCAL_INFERENCE_HANDOFF" `
  --repo-root (Get-Location)
```

Use `--watch` only for an explicitly supervised, activity-driven worker
process. There is no scheduler in this design. Stop the process before
changing the queue, adapter, model, or source pin.

## Handoff contract

Each completed job produces `<job_id>.json` under the handoff directory.
The file is written atomically and is replay-safe: an identical replay is
accepted, while a conflicting handoff fails closed. Interrupted, refused, or
unapproved jobs produce no federation handoff.

The handoff's `publication` field is always `pending`. It is an input to
review and normal federation gates, not an approval or a merge instruction.
The hosted OpenAI Platform route remains a separate lane; the newly available
$40 grant balance is recorded as fallback capacity for that lane and is not
silently consumed by this local Workspace/Codex bridge.
