"""Read-only cross-checks of the server log and the optional workstation startup samples."""
from pathlib import Path
import re

from briefgen.contracts import read
from briefgen.runtime import sha
from scripts.research_q8_metrics import memory, samples


SLOT = re.compile(r"\bid\s+(\d+)\s*\| task (\d+) \| (.+)")
TIMING = re.compile(r"(prompt eval|eval|total) time\s*=\s*([\d.]+) ms /\s*(\d+) tokens")
RELEASE = re.compile(r"stop processing: n_tokens = (\d+), truncated = (\d+)")


def server_tasks(path, requests, expected_sha256):
    """Tandem 8d077f9, one slot. A matching log cannot establish a natural reasoning stop."""
    if sha(path) != expected_sha256:
        raise ValueError("server log changed after inspection")
    rows, launched, issues = [], set(), []
    active = None
    with path.open(errors="replace") as stream:
        for line in stream:
            match = SLOT.search(line)
            if not match:
                continue
            slot, task, message = match.groups()
            message = message.strip()
            if message.startswith("processing task,"):
                if slot != "0" or task in launched or active is not None or message != "processing task, is_child = 0":
                    issues.append(f"task {task}: unexpected launch")
                active = task
                launched.add(task)
                rows.append({"task": task})
                continue
            timing, release = TIMING.match(message), RELEASE.match(message)
            if not (timing or release):
                continue
            if slot != "0" or task != active:
                issues.append(f"task {task}: unmatched server event")
                continue
            row = rows[-1]
            if timing:
                if timing[1] in row:
                    issues.append(f"task {task}: repeated timing")
                row[timing[1]] = (float(timing[2]), int(timing[3]))
            else:
                row["release"] = (int(release[1]), int(release[2]))
                active = None

    attempts = [(label, row) for label, row in requests.items() if row["attempted_generation"]]
    attempts.sort(key=lambda item: item[1]["started"] or 0)
    if len(rows) != len(attempts):
        issues.append(f"{len(rows)} server launches for {len(attempts)} client calls")
    for i, row in enumerate(rows):
        task = row["task"]
        if row.keys() != {"task", "prompt eval", "eval", "total", "release"}:
            issues.append(f"task {task}: missing timing or release")
            continue
        if row["release"][1]:
            issues.append(f"task {task}: truncated")
        if len(rows) != len(attempts):
            continue  # an unmatched launch makes attribution by position unreliable
        label, client = attempts[i]
        if any(client[k] is None for k in ("started", "prompt_ms", "generation_ms", "prompt_tokens", "generated_tokens")):
            issues.append(f"{label}: missing client timing or usage")
            continue
        total = client["prompt_tokens"] + client["generated_tokens"]
        # The last sampled token does not enter the KV cache before release. Logs round to 0.01 ms.
        expected = {"prompt eval": (client["prompt_ms"], client["prompt_tokens"]),
                    "eval": (client["generation_ms"], client["generated_tokens"]),
                    "total": (client["prompt_ms"] + client["generation_ms"], total)}
        for key, (ms, tokens) in expected.items():
            if abs(row[key][0] - ms) > .00501 or row[key][1] != tokens:
                issues.append(f"{label}: {key} differs")
        if row["release"][0] != total - 1 or bool(row["release"][1]) != bool(client["server_truncated"]):
            issues.append(f"{label}: slot release differs")
    return {"log_sha256": expected_sha256, "launches": len(rows), "client_calls": len(attempts),
            "timed": sum("total" in r for r in rows), "released": sum("release" in r for r in rows),
            "truncated": sum(bool(r["release"][1]) for r in rows if "release" in r),
            "timed_eval_seconds": round(sum(r["total"][0] for r in rows if "total" in r) / 1000, 3),
            "issues": issues}


def startup(archive, name):
    """Bind the external observer to this worker and same server before reporting startup peaks."""
    worker = archive / name
    folder = archive / "reports-1214/baselines" / ("startup-" + name)
    if not folder.exists():
        return None
    state = read(folder / "observer.json")
    receipts = ("started.json", "launch.json", "panel/environment.json", "panel/load.json", "panel/runtime.json",
                "panel/loaded.json", "panel/native-probes.json", "panel/study.json")
    if (state["run"] != name or state["source"] != sha(folder.parent / "startup_memory.py")
            or state["api_usd"] != 0 or state["new_inference"] != 0
            or state["measurements"] != {p: sha(folder / p) for p in ("host-memory.jsonl", "gpu-memory.csv")}
            or state["receipts"] != {p: sha(worker / p) for p in receipts if (worker / p).is_file()}):
        raise ValueError("changed startup receipts")
    launch = read(worker / "launch.json")
    if (launch["pid"] != state["worker_pid"] or state["boot"] != launch["identity"][0]
            or state["worker_start"] != read(worker / "started.json")["epoch"]):
        raise ValueError("startup observation belongs to another worker")
    gpu, host = samples(folder)
    if state["ready"]:
        env = read(worker / "panel/environment.json")
        pid = read(worker / "panel/runtime.json")["pid"]
        owner = state["owner"]
        if (len(state["receipts"]) != len(receipts) or env["boot"] != state["boot"]
                or state["session_start"] != env["started_epoch"] or owner["process_identity"][0] != state["boot"]
                or Path(owner["log"]).parts[-3:] != (name, "panel", "model.log")
                or state["server_pid"] != owner["pid"] or pid != owner["pid"]
                or any(r.get("pid", pid) != pid for _, r in host)
                or state["startup_seconds"] != read(worker / "panel/load.json")["startup_seconds_including_weight_verification"]):
            raise ValueError("startup observation belongs to another server")
    totals = memory(gpu, host)
    for key in ("oom_kill", "stall_some_us", "stall_full_us"):
        totals[key] = host[-1][1][key] - host[0][1][key] if len(host) > 1 else None
    return {"observer_sha256": sha(folder / "observer.json"), "ready": state["ready"], "failure": state.get("failure"),
            "observation_seconds": round(state["ended"] - state["started"], 3),
            "worker_to_observer_seconds": round(state["started"] - state["worker_start"], 3),
            "page_bytes": state["page_bytes"], "memory": totals}
