"""Execution adapter for a shared reservation ledger; no provider-specific dependency."""
from decimal import Decimal, ROUND_CEILING
from tools.resource_reservations import reserve, claim, settle, uncertain

def execute(db, key, scope, ceiling_microdollars, invoke):
    state = reserve(db, key, scope, ceiling_microdollars)
    if state != "reserved" and state != "existing:reserved":
        return {"state":state}
    if not claim(db,key):
        return {"state":"not_claimed"}
    try:
        receipt = invoke()
        usage = receipt.get("usage") or {}
        raw = usage.get("cost")
        if raw is None:
            uncertain(db,key)
            return {"state":"uncertain","receipt":receipt}
        cost = Decimal(str(raw))
        if not cost.is_finite() or cost < 0:
            raise ValueError("invalid reported cost")
        actual = int((cost * 1000000).to_integral_value(rounding=ROUND_CEILING))
        settle(db,key,actual)
        return {"state":"settled","receipt":receipt,"actual_microdollars":actual,
                "overrun":actual > ceiling_microdollars}
    except BaseException:
        uncertain(db,key)
        raise
