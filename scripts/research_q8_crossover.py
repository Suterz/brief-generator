"""One local serving session, paired A/B applications; never a release gate."""
import argparse
from contextlib import contextmanager
import fcntl
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

from briefgen.contracts import canonical, digest, read, save
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, final_text, receipt
from scripts.research_q8_capture import body, capture, check_loaded, check_render, probe_modes
from scripts.research_q8_final_contracts import COMPLETION, REASONING
from scripts.research_q8_json_roles import parse_role, result_targets
from scripts.research_q8_single_brief import parse


ARCHIVES = {"A": "q8-single-20-654c29c", "B": "q8-json-20-37d9bf9"}
CASES = ("fresh/dev-03", "fresh/dev-07")
ORDER = [(arm, f"{case}.applications") for i, case in enumerate(CASES) for arm in ("AB" if i % 2 == 0 else "BA")]
ARCHIVE_PIN = "01f4bd548584158fca0fbd6abdf64a4dc7a26989b8859706d7907d9ab9af95af"
PIN = "260fbe717a8ce42762296c8f2239132fcb41f6ad8d31e1af85cca230ffe74172"
REFERENCE = "beb2ec70f3bae29e19141fe8eae888443c46945197a5ab45f84c639e81517ad4"
SAMPLERS = ("top_k", "top_p", "min_p", "samplers", "repeat_penalty", "presence_penalty",
            "frequency_penalty", "typ_p", "mirostat", "speculative.types")
REPO = Path(__file__).resolve().parents[1]
POSTBOOT = "q8-postboot-622f6b0"


def prepare(archive):
    jobs = {}
    for arm, run in ARCHIVES.items():
        folder = archive / run / "panel"
        jobs[arm] = {}
        for case in CASES:
            name = f"{case}.applications"
            data = read(folder / f"{name}.input.json")
            if digest(data["model"]) != REFERENCE:
                raise ValueError(f"{case}: wrong reference model")
            jobs[arm][name] = {"request": data["request"], "preflight": read(folder / f"{name}.preflight.json")}
    if digest(jobs) != PIN:
        raise ValueError("frozen requests or preflights changed")
    for name, job in jobs["A"].items():
        packet = job["request"]["messages"][1]
        if packet != jobs["B"][name]["request"]["messages"][1] or "complete_brief" not in json.loads(packet["content"]):
            raise ValueError("reference arms disagree about the original brief")
    return jobs


def interpret(arm, request, status, text):
    packet = json.loads(request["messages"][1]["content"])
    if arm == "A":
        return parse("applications", status, text, packet)
    # The later determinant pilot added a field absent from the archived 37d9bf9 contract.
    return parse_role(text, status, packet, "applications", premise_quote=True, targets=result_targets(packet),
                      submitted_schema=request["response_format"]["json_schema"]["schema"])


def matched(root, jobs):
    folder = root / "reviewer-v8" / POSTBOOT / "panel"
    if (read(folder / "study.json")["inventory"] != ARCHIVE_PIN
            or read(folder / "finished.json")["captures_sha256"] != sha(folder / "captures.json")):
        raise ValueError("incomplete or changed 1017 post-reboot study")
    controls = {}
    for arm, name in ORDER:
        label = arm + "." + name.replace("/", ".")
        request = jobs[arm][name]["request"]
        schema = request["response_format"]["json_schema"]["schema"] if arm == "B" else None
        if canonical(body(request["messages"], schema=schema)) != (folder / f"{label}.request-wire.json").read_bytes():
            raise ValueError("1214 request differs from the 1017 control")
        ready = read(folder / f"{label}.preflight.json")
        check_render(ready, request, False, jobs[arm][name]["preflight"])
        controls[label] = ready
    return controls


def environment(root):
    def run(*args):
        return subprocess.check_output(args, text=True).strip()
    return {
        "started_epoch": time.time(), "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "system": platform.platform(), "os": platform.freedesktop_os_release()["PRETTY_NAME"],
        "gpu": run("nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.used", "--format=csv"),
        "disk_free": shutil.disk_usage(root).free, "python": sys.executable, "jsonschema": version("jsonschema"),
        "revision": run("git", "-C", str(REPO), "rev-parse", "HEAD"),
        "modified": run("git", "-C", str(REPO), "status", "--porcelain"),
        "api_usd": 0,
    }


def loaded_runtime(pid):
    proc = Path(f"/proc/{pid}")
    mapped = {Path(line.split(maxsplit=5)[5].strip()) for line in (proc / "maps").read_text().splitlines()
              if len(line.split(maxsplit=5)) == 6 and "x" in line.split()[1] and line.split()[5].startswith("/")}
    libraries = {str(path): sha(path) for path in sorted(mapped) if ".so" in path.name}
    for component in ("libllama.so", "libllama-server-impl.so", "libggml-base.so", "libggml-cpu.so",
                      "libggml-cuda.so", "libcuda.so"):
        if not any(Path(p).name.startswith(component) for p in libraries):
            raise ValueError(f"expected live dependency {component} missing")
    return {"libraries": libraries, "arguments": (proc / "cmdline").read_bytes().decode().strip("\0").split("\0"),
            "pid": pid}


@contextmanager
def session(root, out, model):
    """Use both workstation leases, the pinned runtime, an empty directory and a fresh process."""
    with (root / "reviewer-v8/qualification-worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        out.mkdir(parents=True, exist_ok=False)
        info = environment(root)
        save(out / "environment.json", info)
        if info["modified"] or info["jsonschema"] != "4.25.1":
            raise ValueError("use a clean research checkout and the pinned writer interpreter")
        with serving(model, root, out, CONTEXT, reasoning_budget=REASONING, reasoning_effort="low") as call, \
                sample_gpu(out), host_memory(out, call.runtime_pid):
            live = loaded_runtime(call.runtime_pid)
            props = api(call.endpoint, "/props")
            settings = props["default_generation_settings"]
            original = read(root / "reviewer-v8" / ARCHIVES["A"] / "panel/runtime.json")
            params = settings["params"]
            reference = original["props"]["default_generation_settings"]["params"]
            save(out / "runtime.json", {"model": call.identity, "props": props, **live})
            if (props["total_slots"], settings["n_ctx"]) != (1, CONTEXT):
                raise ValueError("unexpected context or slot count")
            if any(params.get(k) != reference.get(k) for k in SAMPLERS):
                raise ValueError("sampler defaults differ from the archived reference")
            if model == "deepseek-q8" and digest(call.identity) != REFERENCE:
                raise ValueError("1017 runtime differs from the archived profile")
            if model == MODEL:
                save(out / "loaded.json", check_loaded(root, call, live, props))
                probe_modes(call)
            yield call


def crossover(root, out, model, jobs):
    results = {}
    controls = matched(root, jobs) if model == MODEL else {}
    with session(root, out, model) as call:
        save(out / "study.json", {"inventory": PIN, "order": ORDER, "archives": ARCHIVES, "model": model,
                                  "grading": sha(REPO / "agent-context/q8-1214-rubric.md")})
        for arm, name in ORDER:
            job = jobs[arm][name]
            request = job["request"]
            label = arm + "." + name.replace("/", ".")
            schema = request["response_format"]["json_schema"]["schema"] if arm == "B" else None
            wire = canonical(request)
            if model == MODEL:
                status = capture(call, label, request["messages"], schema=schema, expected=controls[label])
            else:
                (out / f"{label}.request-wire.json").write_bytes(wire)
                status = receipt(call, label, request["messages"], schema=schema, reasoning=REASONING,
                                 completion=COMPLETION, require_trace=False, expected_render=job["preflight"])
            if status["status"] == "preflight_failure":
                raise ValueError(status["error"])
            if canonical(read(out / f"{label}.input.json")["request"]) != wire:
                raise ValueError("model request changed")
            ready = read(out / f"{label}.preflight.json")
            if status.get("usage", {}).get("prompt_tokens") != ready["rendered_tokens"]:
                raise ValueError("prompt usage differs from preflight or unavailable")
            text = final_text(out, label) if status["scorable"] else ""
            result = interpret(arm, request, status, text)
            results[label] = {"runtime_verified": status["scorable"], "task": result,
                              "same_render": job["preflight"]["rendered_sha256"] == ready["rendered_sha256"],
                              "response_sha256": sha(out / f"{label}.response.json")}
            save(out / "captures.json", results)
    save(out / "finished.json", {"end_epoch": time.time(), "calls": len(results), "grading": "pending",
                                 "captures_sha256": sha(out / "captures.json")})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", required=True, type=Path)
    cli.add_argument("--out", type=Path, help="omit for an offline archive check")
    cli.add_argument("--checkpoint", choices=("1017", "1214"), default="1017")
    args = cli.parse_args()
    os.umask(0o077)
    jobs = prepare(args.root / "reviewer-v8")
    if args.out:
        crossover(args.root, args.out, MODEL if args.checkpoint == "1214" else "deepseek-q8", jobs)
    else:
        if args.checkpoint == "1214":
            matched(args.root, jobs)
        for arm, name in ORDER:
            folder = args.root / "reviewer-v8" / ARCHIVES[arm] / "panel"
            status = read(folder / f"{name}.verification.json")
            result = interpret(arm, jobs[arm][name]["request"], status, final_text(folder, name))
            historical = read(folder / name.split("/")[0] / "task-results.json")
            old = historical[Path(name).stem]["tasks"]["applications"]
            if old != result:
                raise ValueError(f"{arm} {name}: archived application record changed")
            print(arm, name, "archive reproduced")


if __name__ == "__main__":
    main()
