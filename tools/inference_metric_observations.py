"""Normalize reported inference telemetry, without asserting competence."""
from decimal import Decimal
import math

def observations(usage):
    result = []
    for name, aliases, unit in (
        ("input_tokens", ("input_tokens", "prompt_tokens"), "tokens"),
        ("output_tokens", ("output_tokens", "completion_tokens"), "tokens"),
        ("total_tokens", ("total_tokens",), "tokens"),
        ("reported_inference_cost", ("cost",), "USD"),
    ):
        values = [Decimal(str(usage[k])) for k in aliases if usage.get(k) is not None]
        if any(not v.is_finite() or v < 0 for v in values) or len(set(values)) > 1:
            raise ValueError("invalid or conflicting telemetry: " + name)
        if unit == "tokens" and any(v != v.to_integral_value() for v in values):
            raise ValueError("fractional token count")
        value = (int(values[0]) if unit == "tokens" else float(values[0])) if values else None
        if value is not None and not math.isfinite(value):
            raise ValueError("nonfinite metric")
        result.append(dict(name=name,value=value,unit=unit,status="observed" if values else "missing"))
    return result
