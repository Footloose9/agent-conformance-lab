"""Deterministic cross-repository benchmark; no inference credentials required."""
import argparse
import itertools
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns

REVISION="f83f6eb24fe3d1d66917feed80e05f44158ddecf"

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    revision=subprocess.check_output(["git","-C",str(args.source),"rev-parse","HEAD"],text=True).strip()
    if revision!=REVISION:
        raise ValueError("unexpected source revision")
    sys.path.insert(0,str(args.source.resolve()))
    from examples.constraint_registry import default_registry
    from examples.proof_certificate import issue,validate
    registry=default_registry()
    edges=list(itertools.combinations(range(3),2))
    records=[]
    for mask in itertools.product(range(3),repeat=len(edges)):
        r=[e for e,m in zip(edges,mask) if m==1]
        f=[e for e,m in zip(edges,mask) if m==2]
        for a in ([],["connected"],["acyclic"],["connected","acyclic"]):
            truths=[]
            for bits in itertools.product((0,1),repeat=len(edges)):
                g={e for e,b in zip(edges,bits) if b}
                if not set(r)<=g or set(f)&g:
                    continue
                if "connected" in a and len(g)<2:
                    continue
                if "acyclic" in a and len(g)==3:
                    continue
                truths.append(g)
            expected="sat" if truths else "unsat"
            start=perf_counter_ns()
            result=registry.query(3,r,f,assumptions=a)
            elapsed=perf_counter_ns()-start
            packet=None
            accepted=False
            try:
                packet=issue(3,r,f,a,result)
                accepted=validate(json.loads(json.dumps(packet)))
            except (ValueError,KeyError,TypeError):
                pass
            records.append({"required":r,"forbidden":f,"assumptions":a,"expected":expected,"actual":result["status"],"certificate_valid":accepted,"elapsed_ns":elapsed,"certificate":packet})
    failures=sum(x["expected"]!=x["actual"] or not x["certificate_valid"] for x in records)
    args.output.write_text(json.dumps({"source_revision":revision,"cases":len(records),"failures":failures,"records":records},indent=2))
    return int(bool(failures))

if __name__=="__main__":
    raise SystemExit(main())
