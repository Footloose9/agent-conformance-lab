"""Independently authored, deterministic lm-eval integration fixture.

The optional upstream runtime belongs in an isolated test environment only.
The repository's normal test suite imports no external packages.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .lm_eval_aggregate import SOURCE_REVISION

TASK = "fixture-acl-arithmetic-r1"
BACKEND = "acl-fixture-arithmetic-r1"
CASES = ((2, 3, "5"), (4, 8, "12"), (0, 7, "7"), (9, 7, "16"))
MODES = {"correct": 1.0, "one-error": 0.75}


def rows():
    return [
        {"prompt": f"fixture:add {a} {b}", "target": target}
        for a, b, target in CASES
    ]


def answer(prompt: str, mode: str) -> str:
    if mode not in MODES:
        raise ValueError("unsupported fixture mode")
    match = re.fullmatch(r"fixture:add ([0-9]{1,2}) ([0-9]{1,2})", prompt)
    if not match:
        raise ValueError("unexpected fixture prompt")
    a, b = map(int, match.groups())
    if mode == "one-error" and (a, b) == (9, 7):
        return "17"
    return str(a + b)


def dataset(**kwargs):
    from datasets import Dataset, DatasetDict

    if set(kwargs) - {"version", "config_source"} or kwargs.get("version", 1) != 1 or kwargs.get("config_source", "inline") != "inline":
        raise ValueError("unexpected fixture dataset settings")
    return DatasetDict({"test": Dataset.from_list(rows())})


def task_config():
    return {
        "task": TASK,
        "custom_dataset": dataset,
        "test_split": "test",
        "output_type": "generate_until",
        "doc_to_text": "prompt",
        "doc_to_target": "target",
        "num_fewshot": 0,
        "generation_kwargs": {"until": ["\n"], "do_sample": False, "max_gen_toks": 4},
        "metric_list": [
            {"metric": "exact_match", "aggregation": "mean", "higher_is_better": True}
        ],
        "metadata": {"version": 1},
    }


def register_backend():
    from lm_eval.api.model import LM
    from lm_eval.api.registry import register_model

    @register_model(BACKEND)
    class FixtureLM(LM):
        tokenizer_name = "fixture-no-tokenizer"

        def __init__(self, pretrained, mode, **kwargs):
            super().__init__()
            if mode not in MODES or pretrained != f"fixture-arithmetic-{mode}":
                raise ValueError("invalid fixture identity")
            self.mode = mode

        def generate_until(self, requests, disable_tqdm=False):
            return [answer(request.args[0], self.mode) for request in requests]

        def loglikelihood(self, requests, disable_tqdm=False):
            raise NotImplementedError("generation fixture only")

        def loglikelihood_rolling(self, requests, disable_tqdm=False):
            raise NotImplementedError("generation fixture only")

        def get_model_info(self):
            return {"model_revision": f"fixture-r1-{self.mode}"}

    return FixtureLM


def validate_aggregate(document, mode, *, declared_git_hash):
    """Check actual aggregate without rewriting the upstream-reported git hash."""
    if mode not in MODES:
        raise ValueError("unsupported fixture mode")
    if document["git_hash"] != declared_git_hash:
        raise ValueError("upstream reported revision mismatch")
    if document["model_name"] != f"fixture-arithmetic-{mode}":
        raise ValueError("fixture model mismatch")
    config = document["config"]
    if config["model"] != BACKEND or config["model_revision"] != f"fixture-r1-{mode}":
        raise ValueError("fixture backend or revision mismatch")
    if config["limit"] is not None or document["n-shot"][TASK] != 0:
        raise ValueError("unexpected fixture scope")
    if document["n-samples"][TASK] != {"original": len(CASES), "effective": len(CASES)}:
        raise ValueError("fixture count mismatch")
    if document["versions"][TASK] != 1:
        raise ValueError("fixture version mismatch")
    if document["higher_is_better"][TASK]["exact_match"] is not True:
        raise ValueError("metric direction mismatch")
    metric = document["results"][TASK]["exact_match,none"]
    if type(metric) not in (int, float) or metric != MODES[mode]:
        raise ValueError("fixture oracle mismatch")
    return metric


def run(upstream: Path, output_dir: Path):
    upstream = upstream.resolve(strict=True)
    output_dir = output_dir.resolve()
    checkout = subprocess.check_output(
        ["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True
    ).strip()
    if checkout != SOURCE_REVISION:
        raise RuntimeError("unexpected upstream checkout")
    if subprocess.check_output(
        ["git", "-C", str(upstream), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    ).strip():
        raise RuntimeError("upstream tracked files changed")
    declared = subprocess.check_output(
        ["git", "-C", str(upstream), "describe", "--always"], text=True
    ).strip()
    os.environ.update({"HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                       "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"})

    # Python-level guard, not an OS network sandbox. No model/provider is used.
    def deny_network(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname",
                     "socket.gethostbyaddr", "socket.sendto"}:
            raise RuntimeError("network use prohibited in fixture process")

    sys.addaudithook(deny_network)
    sys.path.insert(0, str(upstream))
    os.chdir(upstream)
    import lm_eval
    from lm_eval.loggers import EvaluationTracker
    from lm_eval.tasks import TaskManager

    if not Path(lm_eval.__file__).resolve().is_relative_to(upstream):
        raise RuntimeError("unexpected evaluator import location")
    register_backend()
    evidence = []
    for mode in MODES:
        destination = output_dir / mode
        destination.mkdir(parents=True, exist_ok=False)
        tracker = EvaluationTracker(output_path=str(destination / "aggregate.json"))
        result = lm_eval.simple_evaluate(
            model=BACKEND,
            model_args={"pretrained": f"fixture-arithmetic-{mode}", "mode": mode},
            tasks=[task_config()],
            task_manager=TaskManager(include_defaults=False),
            num_fewshot=0,
            batch_size=1,
            bootstrap_iters=0,
            log_samples=False,
            torch_random_seed=None,
            evaluation_tracker=tracker,
            apply_chat_template=False,
            fewshot_as_multiturn=False,
        )
        if result is None:
            raise RuntimeError("missing evaluator result")
        tracker.save_results_aggregated(result)
        files = list(destination.glob("aggregate_*.json"))
        if len(files) != 1:
            raise RuntimeError("expected exactly one aggregate artifact")
        raw = files[0].read_bytes()
        score = validate_aggregate(json.loads(raw), mode, declared_git_hash=declared)
        evidence.append({"mode": mode, "fixture_exact_match": score,
                         "sample_count": len(CASES),
                         "aggregate_sha256": hashlib.sha256(raw).hexdigest()})
    print(json.dumps({"classification": "synthetic-evaluator-execution",
                      "upstream_checkout": checkout, "upstream_reported_git_hash": declared,
                      "actual_model_inference": False, "results": evidence}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    run(args.upstream, args.output_dir)
