"""Normalize completed benchmark cohorts without claiming model competence."""
import hashlib
import itertools
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

def digest(data):
    return "sha256:"+hashlib.sha256(data).hexdigest()

def normalize(path,kind,revision,run_id):
    raw=Path(path).read_bytes()
    data=json.loads(raw)
    rows=data["records"]
    if kind=="temporal":
        source=data["revision"]
        if sorted(r["mask"] for r in rows)!=list(range(4096)):
            raise ValueError("incomplete temporal cohort")
        failures=sum(not r["passed"] for r in rows)
    elif kind=="structural":
        source=data["source_revision"]
        edges=list(itertools.combinations(range(3),2))
        expected={(tuple(e for e,m in zip(edges,mask) if m==1),tuple(e for e,m in zip(edges,mask) if m==2),tuple(a)) for mask in itertools.product(range(3),repeat=3) for a in ([],["connected"],["acyclic"],["connected","acyclic"])}
        actual={(tuple(map(tuple,r["required"])),tuple(map(tuple,r["forbidden"])),tuple(r["assumptions"])) for r in rows}
        if actual!=expected or len(rows)!=108 or data["cases"]!=108:
            raise ValueError("incomplete structural cohort")
        failures=sum(r["expected"]!=r["actual"] or not r["certificate_valid"] for r in rows)
    else:
        raise ValueError("unknown cohort")
    config={"kind":kind,"source":source,"evaluator":revision}
    config_digest=digest(json.dumps(config,sort_keys=True).encode())
    metrics=[{"name":n,"value":v,"unit":u,"status":"observed"} for n,v,u in [("cases",len(rows),"count"),("cases_passed",len(rows)-failures,"count"),("cases_failed",failures,"count"),("elapsed_total",sum(r["elapsed_ns"] for r in rows),"ns")]]
    return {"schema_version":"agent-conformance-lab.run-result.v1","run":{"run_id":run_id,"adapter_id":"scientia."+kind,"adapter_version":"1","status":"failure" if failures else "success","attempt":int(os.environ.get("GITHUB_RUN_ATTEMPT","1"))},"subject":{"subject_id":"scientia-universalis","source_revision":source,"source_refs":["https://github.com/Footloose9/scientia-universalis"],"model_id":"not-applicable","model_revision":"not-applicable","configuration_digest":config_digest},"cohort":{"id":"scientia-"+kind+"-v1","definition":"Deterministic finite graph cohort; not model competence evidence.","dimensions":{"execution":"deterministic","kind":kind}},"evaluator":{"kind":"deterministic","id":"scientia-"+kind+"-oracle","revision":revision},"outcomes":{"metrics":metrics,"failures":[{"code":"oracle-mismatch","class":"task","message":str(failures)+" cases failed"}] if failures else [],"artifacts":[{"name":Path(path).name,"digest":digest(raw),"media_type":"application/json","visibility":"public"}]},"provenance":{"generated_by":"benchmark_run_result","created_at":datetime.now(timezone.utc).isoformat(),"replay_status":"replayable","run_manifest_digest":config_digest,"inputs":[Path(path).name]}}

if __name__=="__main__":
    path,kind,revision,run_id,out=sys.argv[1:]
    Path(out).write_text(json.dumps(normalize(path,kind,revision,run_id),indent=2))
