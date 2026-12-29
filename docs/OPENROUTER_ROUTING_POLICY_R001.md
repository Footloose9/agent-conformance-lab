# OpenRouter routing policy R001

This file registers the first paid OpenRouter routing decision supported by durable federation benchmark evidence.

## Active registration

- Preferred paid candidate for explicitly dispatched inference: `deepseek/deepseek-v4.1-flash-1214`
- Qualified comparison candidate: `thinkingmachines/inkling-2-small`
- Credential reference: `OPEN_ROUTER`
- Provider fallback: disabled
- Structured outputs: required
- Automatic schedule: disabled
- Repository mutation authority: none

DeepSeek passed 8/8 synthetic contracts in R001 and 16/16 in the selected-model repeatability run R002. Inkling passed the same 8/8 and 16/16 sets. DeepSeek’s confirmed R002 spend was approximately nine times lower.

## Explicit exclusions

GPT-OSS 20B remains unqualified because two of eight R001 responses violated the temporal-ancestry output contract. GPT-OSS 120B remains pending retest because its first request was rate-limited before capability evaluation.

## Boundary

This is registration metadata, not an autonomous provider switch. Any use requires an explicit workflow dispatch, retains artifact receipts, obeys the hard budget and no-fallback controls, and cannot publish or mutate a repository. Qualification establishes only the declared synthetic evidence contract; it does not establish general superiority or authority.
