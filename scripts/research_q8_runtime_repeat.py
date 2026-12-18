"""Replay two frozen application requests on 1017 with auto and fixed MoE sharing."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from briefgen.contracts import canonical, read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, final_text, receipt
from scripts.research_q8_final_contracts import COMPLETION, REASONING
from scripts.research_q8_single_brief import parse


LABELS = ("brief-03.applications", "brief-07.applications")
ARMS = {"auto": ("auto", "auto"), "fixed": ("0.2", "0")}


def prepare(prior):
    jobs = {}
    for label in LABELS:
        request = read(prior / f"{label}.input.json")["request"]
        system, brief = request["messages"]
        if (system["role"], brief["role"]) != ("system", "user") or request != {
            "messages": [system, brief], "cache_prompt": False, "max_tokens": COMPLETION,
            "seed": 437, "temperature": 1.0,
        }:
            raise ValueError("expected the exact frozen delimiter request")
        if "complete_brief" not in json.loads(brief["content"]):
            raise ValueError("missing complete brief")
        jobs[label] = {
            "request": request,
            "wire_sha256": sha256(canonical(request)).hexdigest(),
            "render": read(prior / f"{label}.preflight.json"),
        }
    return jobs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        cli.add_argument(f"--{name}", type=Path, required=True)
    args = cli.parse_args()
    jobs = prepare(args.prior)
    archived_model = read(args.prior.parent / "runtime.json")["model"]
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "study.json", {"prior": str(args.prior), "arms": ARMS, "order": LABELS, "jobs": jobs})

    for arm, shares in ARMS.items():
        out = args.out / arm
        out.mkdir()
        with serving("deepseek-q8", args.root, out, CONTEXT, reasoning_budget=REASONING,
                     reasoning_effort="low", moe_cpu_shares=shares) as call, sample_gpu(out), host_memory(
                         out, call.runtime_pid):
            if {key: value for key, value in call.identity.items() if key != "moe_cpu_shares"} != archived_model:
                raise ValueError("runtime or model differs from frozen reference")
            props = api(call.endpoint, "/props")
            if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
                raise ValueError("unexpected Q8 context or slot count")
            save(out / "runtime.json", {"model": call.identity, "props": props})
            results = {}
            for label, spec in jobs.items():
                messages = spec["request"]["messages"]
                status = receipt(call, label, messages, reasoning=REASONING, completion=COMPLETION,
                                 require_trace=False, expected_render=spec["render"])
                if status["status"] != "preflight_failure":
                    actual = read(out / f"{label}.input.json")["request"]
                    if sha256(canonical(actual)).hexdigest() != spec["wire_sha256"]:
                        raise ValueError("submitted request differs from frozen reference")
                text = final_text(out, label) if status["scorable"] else ""
                results[label] = parse("applications", status, text, json.loads(messages[1]["content"]))
                save(out / "task-results.json", results)


if __name__ == "__main__":
    main()
