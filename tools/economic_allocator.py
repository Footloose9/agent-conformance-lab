"""Pure allocation decisions; no inference, billing or reservation side effects."""
from decimal import Decimal

def money(value):
    if value is None:
        return None
    result = Decimal(str(value))
    if not result.is_finite() or result < 0:
        raise ValueError("invalid monetary value")
    return result

def allocate(task, resources):
    if task.get("deterministic_sufficient") is True:
        return {"state": "selected", "resource": "deterministic"}
    eligible, rejected = [], []
    for r in resources:
        reason = None
        cost = money(r.get("estimated_cost"))
        allowance = money(r.get("authorized_remaining"))
        balance = money(r.get("observed_balance"))
        if r.get("availability") != "available":
            reason = "unavailable_or_unknown"
        elif task["capability"] not in r.get("qualified_capabilities", []):
            reason = "unqualified"
        elif cost is None:
            reason = "unknown_cost"
        elif cost == 0 and r.get("free_verified") is not True:
            reason = "unverified_free_price"
        elif cost > 0 and (allowance is None or allowance < cost):
            reason = "insufficient_authorized_allowance"
        elif cost > 0 and balance is not None and balance < cost:
            reason = "insufficient_observed_balance"
        elif cost > 0 and task.get("paid_eligible") is not True:
            reason = "paid_not_justified"
        if reason:
            rejected.append({"resource": r["id"], "reason": reason})
        else:
            eligible.append((r, cost))
    if not eligible:
        return {"state": "deferred", "rejected": rejected}
    # High-value tasks may favor demonstrated competence; otherwise prefer cost.
    if task.get("paid_eligible") is True:
        eligible.sort(key=lambda x: (-x[0].get("verified_score", 0), x[1], x[0]["id"]))
    else:
        eligible.sort(key=lambda x: (x[1], -x[0].get("verified_score", 0), x[0]["id"]))
    r, cost = eligible[0]
    return {"state": "proposed", "resource": r["id"], "estimated_cost": str(cost),
            "reservation_required": cost > 0, "rejected": rejected}
