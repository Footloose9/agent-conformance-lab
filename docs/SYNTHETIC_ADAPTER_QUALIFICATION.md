# Synthetic Adapter Qualification

This harness qualifies the neutral runner contract using offline synthetic adapters. It does not benchmark a model, contact a provider, load a runtime, invoke tools, or establish production safety.

## Cases

The catalog exercises:

- completed lifecycle;
- explicit refusal;
- explicit timeout result;
- result identity mismatch;
- adapter exception with sensitive-looking exception text;
- malformed descriptor;
- cleanup failure;
- pre-cancelled request.

Each case declares an expected lifecycle status. The harness reports pass/fail for the contract case only; it does not produce a model score or universal quality measure.

## Run

```text
python -m unittest discover -s tests -v
```

The synthetic adapters declare a non-network, non-filesystem execution policy. They are fixtures for boundary testing, not implementation examples for a live provider.

## Qualification boundary

A passing synthetic case establishes only that the current runner handles that declared failure or lifecycle condition as tested. It does not establish:

- correctness of a model or provider;
- enforcement by an external runtime;
- safety of a credential or network boundary;
- reproducibility outside the tested environment;
- qualification of any future adapter.

Every concrete adapter must pass equivalent adversarial cases with its own declared capabilities, permissions, resource limits, and provenance.
