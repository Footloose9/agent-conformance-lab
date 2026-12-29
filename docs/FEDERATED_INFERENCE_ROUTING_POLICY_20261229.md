# Federated inference routing policy

This policy records the owner-authorized inference order for read-only federation
work. It does not grant any model authority to publish, merge, sign, or mutate a
repository.

## Ordered routes

1. Workspace Codex: the verified local ChatGPT/Codex session using
   `gpt-5.6-luna` at high reasoning effort.
2. OpenAI Platform grant: the separate grant-credit route.
3. OpenRouter paid DeepSeek: `deepseek/deepseek-v4.1-flash-1214`, qualified by
   R001 and R002, with a hard per-model budget of $0.25.
4. OpenRouter free: the zero-price `openrouter/free` route.

The OpenAI grant and paid DeepSeek routes are a co-equal paid pair. Comparable
paid workloads should be split approximately 50/50 by matched fixtures or
alternating workload digests, with independent receipts for each route. This is
balanced explicit dispatch, not an automatic background scheduler.

The first two routes are distinct billing domains. Workspace Codex does not use
the OpenAI API key, and the OpenAI grant route does not represent Workspace
subscription capacity. No Codex API key is assumed.

## Fallback and cost controls

Fallback is ordered, explicit, and receipt-producing. A provider may not silently
substitute another model. OpenRouter provider fallback remains disabled. Free
routes have a zero price cap. Both paid routes require explicit workflow
dispatch. DeepSeek retains its existing qualification receipts; an OpenAI HTTP
refusal remains an availability state and is not treated as a capability result.

All inference remains read-only with deterministic post-validation. Truncation,
schema failure, HTTP refusal, or budget exhaustion is a recorded availability or
validation state, not permission to publish or mutate a repository.

## Execution boundary

Automatic schedules remain disabled. This file enables the declared route order
for explicit dispatch; it does not claim that a hidden background router has
been installed. The Launchpad local Codex handoff listener remains the active
local receipt intake.
