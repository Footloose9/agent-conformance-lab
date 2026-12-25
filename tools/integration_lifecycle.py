"""Advisory lifecycle projection. Evidence producers remain independently responsible."""
import re

STAGES=("qualified","integrated","activated","actualized","reconciled")

def project(candidate, evidence):
    if not isinstance(candidate,str) or not re.fullmatch(r"[0-9a-f]{40}",candidate):
        raise ValueError("exact candidate revision required")
    records=list(evidence)
    accepted=[]
    binding=candidate
    for stage in STAGES:
        matches=[r for r in records if r.get("stage")==stage and r.get("revision")==binding]
        if not matches or any(r.get("status")!="pass" or not isinstance(r.get("reference"),str) or not r["reference"].strip() for r in matches):
            return {"candidate":candidate,"revision":binding,"completed":accepted,"next":stage,"complete":False,"authority":"advisory"}
        if stage=="integrated":
            revisions={r.get("integrated_revision") for r in matches}
            if len(revisions)!=1 or not all(isinstance(x,str) and re.fullmatch(r"[0-9a-f]{40}",x) for x in revisions):
                raise ValueError("unambiguous integrated revision required")
            binding=revisions.pop()
        accepted.append(stage)
    return {"candidate":candidate,"revision":binding,"completed":accepted,"next":None,"complete":True,"authority":"advisory"}
