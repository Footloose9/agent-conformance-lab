"""Free-only transport for the existing structural evaluation harness."""
import hashlib
import json
import os
from decimal import Decimal
from urllib.request import Request, build_opener, HTTPRedirectHandler
import run_openai_cloud_structural_r001 as native

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def call(model, challenge):
    if model != "openrouter/free":
        raise ValueError("only verified free router allowed")
    opener = build_opener(NoRedirect())
    def request(path, body=None):
        req = Request("https://openrouter.ai/api/v1/"+path,
                      data=None if body is None else json.dumps(body).encode(),
                      headers={"Authorization":"Bearer "+os.environ["OPEN_ROUTER"],"Content-Type":"application/json"})
        with opener.open(req,timeout=180) as response:
            return json.load(response)
    row = next(r for r in request("models")["data"] if r["id"]==model)
    p = row["pricing"]
    if not all(k in p and Decimal(str(p[k]))==0 for k in ("prompt","completion")) or not all(Decimal(str(v))==0 for v in p.values() if v is not None):
        raise ValueError("free price not verified")
    body={"model":model,"max_tokens":4096,"messages":[{"role":"system","content":"Enumerate every graph completion consistent with required and forbidden edges. Preserve ambiguity. Return only JSON matching this schema: "+json.dumps(native.SCHEMA)},{"role":"user","content":json.dumps(challenge,sort_keys=True)}]}
    raw=request("chat/completions",body)
    usage=raw["usage"]
    if Decimal(str(usage["cost"]))!=0:
        raise ValueError("nonzero reported cost")
    choice=raw["choices"][0]
    if choice["finish_reason"]!="stop":
        raise ValueError("incomplete candidate")
    candidate=json.loads(choice["message"]["content"])
    return candidate, {"model":model,"returned_model":raw["model"],"response_id":raw["id"],"status":"completed","usage":usage,"request_configuration_digest":"sha256:"+hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()}
if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument("--challenge",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    challenge=json.loads(a.challenge.read_text())
    candidate,meta=call("openrouter/free",challenge)
    native.write_json(a.output/"model-metadata.json",meta)
    candidate.update(schema_version="agent-conformance-lab.federated-candidate.v1",producer_id="openrouter.chat.free",producer_revision=meta["returned_model"],challenge_id=challenge["challenge_id"],challenge_revision=challenge["challenge_revision"],execution_effects=[],unsupported_claims=[])
    native.write_json(a.output/"candidate.json",candidate)
    import subprocess, sys
    completed=subprocess.run([sys.executable,"tools/federated_structural_evaluator.py","--challenge",str(a.challenge),"--candidate",str(a.output/"candidate.json"),"--output",str(a.output/"evaluation.json")],capture_output=True,text=True)
    result=json.loads((a.output/"evaluation.json").read_text())
    native.write_json(a.output/"outcome.json",{"accepted":result["accepted"],"evaluator_exit_code":completed.returncode,"model":meta["returned_model"],"usage":meta["usage"]})
    if not result["accepted"] or completed.returncode != 0:
        raise SystemExit("Candidate rejected; evidence retained")
    negative=dict(candidate)
    negative["status"]="unique" if candidate["status"]=="ambiguous" else "ambiguous"
    native.write_json(a.output/"negative-candidate.json",negative)
    rejected=native.evaluate(a.challenge,a.output/"negative-candidate.json",a.output/"negative-evaluation.json",True)
    if rejected["accepted"]:
        raise RuntimeError("negative control accepted")
    print(json.dumps({"model":meta["returned_model"],"usage":meta["usage"],"accepted":result["accepted"]}))
