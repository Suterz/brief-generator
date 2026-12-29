"""First-attempt journal and workstation limits shared by all five diagnostic blocks."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import threading
import time

from briefgen.contracts import digest, read, save
from briefgen.runtime import process_identity, sha
from scripts.research_q8_audit import audit_call
from scripts.research_q8_diagnostic_inventory import LIMITS
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_metrics import SUFFIXES


class StopCampaign(BaseException):
    """Do not let a safety stop turn into an ordinary failed model answer."""


def resources(root, owner, *, gpu=None, detail=False):
    host = {key: int(value.split()[0]) for line in Path("/proc/meminfo").read_text().splitlines()
            for key, value in (line.split(":", 1),) if key in {"MemAvailable", "SwapTotal", "SwapFree"}}
    vm = {k: int(v) for k, v in (line.split() for line in Path("/proc/vmstat").read_text().splitlines())
          if k in {"pswpin", "pswpout", "oom_kill"}}
    if gpu is None:
        raw = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used,memory.total,temperature.gpu",
                                       "--format=csv,noheader,nounits"], timeout=10, text=True)
        gpu = tuple(map(int, raw.strip().split(",")))
    used, total, temp = gpu
    row = {"epoch": time.time(), **host, **vm, "used_mib": used, "total_mib": total, "temperature_c": temp,
           "free_bytes": shutil.disk_usage(root).free}
    fields = {"VmRSS", "VmHWM", "VmSwap"}
    if detail:
        fields.update(("RssAnon", "RssFile", "RssShmem", "VmData"))
        row.update({k: int(v) for k, v in (line.split() for line in Path("/proc/vmstat").read_text().splitlines())
                    if k.startswith(("pgscan_", "allocstall", "workingset_refault"))})
        pressure = Path("/proc/pressure/memory")
        if pressure.exists():
            row["memory_pressure"] = pressure.read_text().splitlines()
    if owner.is_file():
        try:
            pid = read(owner)["pid"]
            status = Path(f"/proc/{pid}/status").read_text()
        except (FileNotFoundError, ProcessLookupError):
            pass  # process started or exited during a sample
        else:
            row.update(pid=pid, **{k: int(v.split()[0]) for k, v in (line.split(":", 1)
                       for line in status.splitlines()) if k in fields})
    return row


def hazard(row, baseline):
    if row["free_bytes"] < 8 * 2**30:
        return "low disk reserve"
    if row["oom_kill"] != baseline["oom_kill"] or row["MemAvailable"] < 2 * 2**20:
        return "host memory pressure"
    if row.get("VmSwap", 0) > 2**20 or row["SwapFree"] < baseline["SwapFree"] - 2 * 2**20:
        return "excess swap"
    if row["temperature_c"] >= 88 or row["total_mib"] - row["used_mib"] < 128:
        return "GPU temperature or memory pressure"
    return None


@contextmanager
def safety(root, path, remaining, *, fast=False):
    """Bound the whole serving interval, including startup. Allow time for orderly teardown."""
    if remaining <= 30:
        raise StopCampaign("model-hour limit")
    owner = root / "runtime/tandem/gpu-runtime-owner.json"
    stop, faults = threading.Event(), []

    def interrupt(number, _):
        raise StopCampaign(faults[0] if number == signal.SIGUSR1 else "model-hour limit")

    def observe(stream):
        initial = None
        gpu = None
        sampled = 0
        try:
            while not stop.is_set():
                now = time.monotonic()
                if fast:
                    row = resources(root, owner, gpu=gpu if now - sampled < 5 else None, detail=True)
                    if now - sampled >= 5:
                        gpu = row["used_mib"], row["total_mib"], row["temperature_c"]
                        sampled = now
                else:
                    row = resources(root, owner)
                initial = initial or row
                error = hazard(row, initial)
                print(json.dumps({**row, "hazard": error}), file=stream, flush=True)
                if error:
                    raise ValueError(error)
                stop.wait(1 if fast or "pid" not in row else 5)
        except Exception as error:
            faults.append(str(error))
            if not stop.is_set():
                os.kill(os.getpid(), signal.SIGUSR1)

    with path.open("x") as stream:
        before = {sig: signal.signal(sig, interrupt) for sig in (signal.SIGALRM, signal.SIGUSR1)}
        thread = threading.Thread(target=observe, args=(stream,), daemon=True)
        try:
            signal.setitimer(signal.ITIMER_REAL, remaining - 30)
            thread.start()
            yield
        finally:
            stop.set()
            if thread.ident is not None:
                thread.join()
            signal.setitimer(signal.ITIMER_REAL, 0)
            for sig, handler in before.items():
                signal.signal(sig, handler)
        if faults:
            raise StopCampaign(faults[0])


def first_write(path, value):
    """The campaign lock serializes writes. Atomic rename exposes only complete events."""
    if path.exists() or path.is_symlink():
        raise ValueError(f"cannot overwrite an attempt: {path.name}")
    save(path, value)


@dataclass
class Budget:
    head: str
    primary: int = 0
    conditional: int = 0
    model_seconds: float = 0
    session_seconds: float = 0
    prompt_tokens: int = 0
    generated_tokens: int = 0
    reasoning_tokens: int = 0
    api_usd: int = 0

    def remaining(self):
        return LIMITS["model_seconds"] - max(self.session_seconds, self.model_seconds)

    def authorize(self, kind):
        if kind not in {"primary", "conditional"} or getattr(self, kind) >= LIMITS[kind]:
            raise ValueError("unauthorized or exhausted call allowance")
        if self.api_usd or self.remaining() <= 0:
            raise ValueError("exhausted time or invalid spend")

    def settle(self, event):
        kind = event["attempt"]["kind"]
        self.authorize(kind)
        if event["attempt"]["before"] != asdict(self):
            raise ValueError("changed budget or receipt chain")
        setattr(self, kind, getattr(self, kind) + 1)
        self.model_seconds += event["wall_seconds"]
        for key in ("prompt_tokens", "generated_tokens", "reasoning_tokens"):
            if key != "reasoning_tokens" or event[key] is not None:
                setattr(self, key, getattr(self, key) + event[key])
        self.head = digest(event)

    def close(self, identity):
        self.session_seconds += identity["end"] - identity["start"]
        self.head = digest([self.head, identity])
        if self.remaining() < 0:
            raise ValueError("model time exceeded")


def authorize(inventory, index, label, request, tokenizer):
    """Every primary is ordered. Only workflow() can supply a conditional request."""
    config, order = inventory["config"], inventory["order"]
    if (not label or Path(label).name != label or request["seed"] != config["seed"]
            or request["temperature"] != 1.0 or request["cache_prompt"] is not False
            or request["max_tokens"] != 13800 or "response_format" not in request
            or set(request) != {"messages", "cache_prompt", "seed", "temperature", "max_tokens", "response_format"}):
        raise ValueError("unexpected request settings")
    if index < len(order):
        if order[index] != label or inventory["renders"][label]["request_sha256"] != digest(request):
            raise ValueError("primary order or identity changed")
        return "primary", inventory["renders"][label]
    citation = label.startswith("citation-")
    case, role = label.removeprefix("citation-").rsplit(".", 1)
    roles = {name.replace("/", "."): assigned for name, assigned in config["roles"].items()}
    writer = role.startswith("repair-") and role[7:].isdecimal()
    if (case not in roles or (citation and not config["citation_rereview"])
            or not (writer or (citation and role in roles[case]))
            or len(request["messages"]) != (3 if writer else 2)):
        raise ValueError("unauthorized conditional call")
    return "conditional", {**offline_render(tokenizer, request), "request_sha256": digest(request)}


def attempt(budget, folder, index, label, kind, request):
    budget.authorize(kind)
    return {"run": folder.parent.parent.name, "block": folder.name, "position": index + 1,
            "label": label, "kind": kind, "request_sha256": digest(request), "before": asdict(budget)}


def settlement(folder, entry, request, model, tokenizer, render, ids, *, retain_unscorable=False):
    """Independently check the live transaction. An invalid JSON answer is still a first attempt."""
    label = entry["label"]
    audit = audit_call(folder, label, request, model, tokenizer=tokenizer)
    if (audit["request_sha256"] != render["request_sha256"] or not audit.get("raw_id")
            or audit["raw_id"] in ids or audit["token_ids_sha256"] != render["token_ids_sha256"]
            or audit["rendered_sha256"] != render["prompt_sha256"]):
        raise ValueError(f"{label}: incomplete execution, duplicate identity or changed render")
    raw = read(folder / f"{label}.response.json")
    record = read(folder / f"{label}.json")
    usage, timings = raw["usage"], raw.get("timings", {})
    unreported = (retain_unscorable and not audit["execution"] and audit["reasoning_state"] == "not-reported"
                  and record["reasoning_tokens"] is None and record["reasoning_chars"] == 0
                  and record["finish_reason"] == "stop")
    if (record["server_truncated"] or record["status"] not in {"complete", "truncated"}
            or record["finish_reason"] not in {"stop", "length"} or not record["wall_seconds"] > 0
            or (record["reasoning_tokens"] is None and not unreported) or usage["prompt_tokens"] != render["tokens"]
            or (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or timings.get("cache_n")
            or not 0 < usage["completion_tokens"] <= request["max_tokens"]
            or not all(timings.get(k, 0) > 0 for k in ("prompt_ms", "predicted_ms"))):
        raise ValueError(f"{label}: missing telemetry, invalid termination or cached prompt")
    files = {suffix: sha(folder / f"{label}{suffix}") for suffix in (*SUFFIXES, ".json")}
    event = {"attempt": entry, "audit": audit, "files": files, "wall_seconds": record["wall_seconds"],
             "prompt_tokens": usage["prompt_tokens"], "generated_tokens": usage["completion_tokens"],
             "reasoning_tokens": record["reasoning_tokens"], "api_usd": 0}
    return event


def ensure_server(call, identity):
    if not identity or process_identity(call.runtime_pid) != identity:
        raise ValueError("serving process changed")
