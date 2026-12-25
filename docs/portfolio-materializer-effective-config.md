# Source materializer configuration boundary

Does the existing conversion-filter restriction match the configuration Git
uses? The offline regression tests require included and worktree-specific
filter definitions to block a valid proposal without changing the index or
guide. An unrelated configuration value mentioning `filter.` must not block it.

Retained run 51780330081 identified this gap. The current materializer already
quarantines proposal objects and promotes only reachable objects, so this change
does not replay earlier object-store patches. Both hosted callers use the same
materializer for original-base reconstruction. No current local issue or
research work digest was supplied for this repair.

The publisher's separate rebase apply is outside this guard. Promotion excludes
rebased receipts, but accurate draft labeling and merge-time base enforcement
remain open. Tree reconstruction is not independent regression evidence. Missed
events, partial publication, and destination-local authority remain separate.
