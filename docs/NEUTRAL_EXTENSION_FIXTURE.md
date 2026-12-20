# Neutral Extension Fixture

The neutral extension fixture is an offline contract test, not a model adapter
or production integration. It declares an arbitrary transport family and an
arbitrary capability label, then runs through the unchanged neutral lifecycle.

## What it proves

The fixture demonstrates that:

- the core does not require a provider or protocol registry;
- transport families remain open extension values;
- capability labels remain open extension values;
- adapter identity is declared by the adapter rather than inferred from a
  display name;
- the generic runner can discover, prepare, execute, collect, and close an
  adapter it has never seen before.

The fixture performs no network access, filesystem access, credential lookup,
model loading, or tool execution.

## What it does not prove

It does not establish model quality, interoperability with any external
service, protocol correctness, or production safety. Those claims require
separate adapter-specific evidence under the same neutral contract.

## Acceptance test

```text
python -m unittest discover -s tests -q
```

The test `test_unregistered_transport_runs_through_neutral_core` is the
executable agnosticism check. Its transport and capability labels are
intentionally invented so that passing cannot depend on a pre-existing named
integration.
