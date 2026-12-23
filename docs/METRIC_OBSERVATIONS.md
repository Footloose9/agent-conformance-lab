# Typed metric observations

The neutral result contract accepts legacy numeric metrics and a typed mapping
for measurements whose unit or availability matters.

A typed observation has:

    {"value": 12.5, "unit": "ms", "status": "observed"}

The status may be observed, missing, or not-applicable. Missing and
not-applicable values use null; they are never silently converted to zero.
Units describe the reported measurement and do not make unlike runtime
configurations comparable. Comparison still requires the declared cohort and
execution context to align.

Legacy entries such as {"latency_ms": 12.5} remain valid for compatibility.
Adapters should prefer typed observations for resource metrics, especially when
a measurement was unavailable or not meaningful for a particular run.

The contract is data-only. It does not measure a process, contact a provider,
validate hardware telemetry, calculate costs, or grant comparison or
publication qualification.
