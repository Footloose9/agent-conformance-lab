"""Pure federated obligation identity and lifecycle; no scheduling side effects."""
import hashlib
import json

REPOSITORIES = frozenset("agent-conformance-lab acpx hyperfabric-evolution pro-se-legal-assistant scientia-universalis clawmas-repository-archaeologist".split())
HANDLERS = frozenset(("native-engineering", "rara-advisory", "source-promotion", "upstream-reconciliation"))

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()

def obligation(repository, handler, inputs, effects):
    name = repository.casefold()
    if name not in {"footloose9/" + r for r in REPOSITORIES} or handler not in HANDLERS:
        raise ValueError("unknown destination or handler")
    if not isinstance(inputs, dict) or not effects or any(not isinstance(e, str) or not e for e in effects):
        raise ValueError("explicit substantive inputs and effects required")
    record = dict(schema="portfolio-obligation.v1", repository=name, handler=handler, inputs=inputs, effects=sorted(set(effects)))
    return dict(record, identity=digest(record))

def reduce_state(record, observations):
    """Consume qualified observations; caller must authenticate and verify evidence."""
    identity = record["identity"]
    if digest({k:v for k,v in record.items() if k != "identity"}) != identity:
        raise ValueError("obligation identity mismatch")
    proofs, active, failed = set(), set(), set()
    admitted = eligible = False
    successor = None
    for event in observations:
        if event["obligation"] != identity:
            raise ValueError("foreign observation")
        kind = event["kind"]
        if kind == "admitted":
            admitted = True
        elif kind == "eligible":
            eligible = True
        elif kind == "attempt-active":
            active.add(event["attempt"])
        elif kind == "attempt-ended":
            failed.add(event["attempt"])
        elif kind == "effect-verified":
            if event["effect"] not in record["effects"] or not event.get("evidence"):
                raise ValueError("invalid effect evidence")
            proofs.add(event["effect"])
        elif kind == "superseded":
            candidate = event["successor"]
            if candidate == identity or not event.get("reconciliation") or (successor and successor != candidate):
                raise ValueError("invalid supersession")
            successor = candidate
        else:
            raise ValueError("unknown observation")
    missing = sorted(set(record["effects"]) - proofs)
    state = ("discovered" if not admitted else "fulfilled" if not missing else
             "superseded" if successor else "executing" if active - failed else
             "interrupted" if failed else "eligible" if eligible else "admitted")
    return dict(state=state, missing=missing, active=sorted(active-failed), successor=successor)
