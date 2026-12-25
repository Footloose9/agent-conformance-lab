"""Compare typed precedence against an independent permutation oracle."""
import itertools
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns

REV="3b7a88a437113acc33450e05287d8fafa3ad50cf"

def main(source,output):
    if subprocess.check_output(["git","-C",source,"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError("source revision mismatch")
    sys.path.insert(0,str(Path(source).resolve()))
    from examples.typed_temporal import analyze
    nodes=list("abcd")
    edges=list(itertools.permutations(nodes,2))
    orders=[{n:i for i,n in enumerate(p)} for p in itertools.permutations(nodes)]
    records=[]
    for mask in range(1<<len(edges)):
        observed={e for i,e in enumerate(edges) if mask>>i&1}
        valid=[p for p in orders if all(p[a]<p[b] for a,b in observed)]
        expected={e for e in edges if valid and all(p[e[0]]<p[e[1]] for p in valid)}
        evidence=[{"source":a,"target":b,"relation":"precedes","evidence":"fixture"} for a,b in sorted(observed)]
        evidence.append({"source":"d","target":"a","relation":"consumes","evidence":"mixed-control"})
        start=perf_counter_ns()
        result=analyze(nodes,evidence)
        elapsed=perf_counter_ns()-start
        actual={(c["source"],c["target"]) for c in result["conditional_precedence"]}
        witnesses=all(c["witness"][0]==c["source"] and c["witness"][-1]==c["target"] and all(e in observed for e in zip(c["witness"],c["witness"][1:])) for c in result["conditional_precedence"])
        cycles=all(len(p)>1 and p[0]==p[-1] and all(e in observed for e in zip(p,p[1:])) for p in result["cycle_witnesses"])
        passed=result["precedence_consistent"]==bool(valid) and actual==expected and witnesses and cycles and (bool(valid) or bool(result["cycle_witnesses"]))
        records.append({"mask":mask,"passed":passed,"elapsed_ns":elapsed,"false_positive":len(actual-expected),"false_negative":len(expected-actual)})
    Path(output).write_text(json.dumps({"revision":REV,"records":records},indent=2))
    return int(not all(r["passed"] for r in records))

if __name__=="__main__":
    raise SystemExit(main(*sys.argv[1:]))
