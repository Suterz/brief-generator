"""Read-only execution accounting for a Q8 research server and all its attempted requests."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha


HOST_ZONE = ZoneInfo("Europe/Zurich")  # nvidia-smi writes local time on the workstation
SUFFIXES = (".verification.json", ".input.json", ".request-wire.json", ".response.json", ".preflight.json")


def optional(path):
    return read(path) if path.is_file() else {}


def samples(folder):
    gpu, host = [], []
    if (path := folder / "gpu-memory.csv").is_file():
        with path.open() as stream:
            for row in csv.reader(stream):
                if not row or row[0].strip() == "timestamp":
                    continue
                try:
                    dt = datetime.strptime(row[0].strip(), "%Y/%m/%d %H:%M:%S.%f")
                    gpu.append((dt.replace(tzinfo=HOST_ZONE).timestamp(), int(row[2])))
                except (ValueError, IndexError):
                    continue  # preserve possible driver errors in the original file
    if (path := folder / "host-memory.jsonl").is_file():
        with path.open() as stream:
            for line in stream:
                row = json.loads(line)
                host.append((row["epoch"], row))
    return sorted(gpu), sorted(host, key=lambda row: row[0])


def interval(rows, start, end):
    return rows[bisect_left(rows, start, key=lambda row: row[0]):bisect_right(rows, end, key=lambda row: row[0])]


def memory(gpu, host):
    result = {"gpu_samples": len(gpu), "host_samples": len(host),
              "peak_vram_mib": max((value for _, value in gpu), default=None)}
    for field, key in (("VmRSS", "peak_rss_gib"), ("Pss", "peak_pss_gib"), ("VmSwap", "peak_process_swap_gib"),
                       ("MemAvailable", "min_host_available_gib")):
        values = [row[field] for _, row in host if field in row]
        extreme = min if field == "MemAvailable" else max
        result[key] = round(extreme(values) / 2**20, 4) if values else None
    swap = [row["SwapTotal"] - row["SwapFree"] for _, row in host if "SwapTotal" in row and "SwapFree" in row]
    result["peak_host_swap_gib"] = round(max(swap) / 2**20, 4) if swap else None
    for field, key in (("pswpin", "host_swap_in_pages"), ("pswpout", "host_swap_out_pages"),
                       ("process_major_faults", "process_major_faults")):
        values = [row[field] for _, row in host if field in row]
        result[key] = values[-1] - values[0] if len(values) > 1 else None
    return result


def stage(label, request):
    if request.get("chat_template_kwargs", {}).get("enable_thinking") is False:
        return "extraction"
    if label.startswith(("A.", "B.")):
        return label[0]
    if "adjudication/" in label or ".objection" in label:
        return "adjudication"
    if "repair-selection/" in label or ".repair-" in label:
        return "repair"
    return "science"


def transaction(folder, name, gpu, host):
    def file(suffix):
        return folder / (name + suffix)
    ready = optional(file(".preflight.json"))
    status = optional(file(".verification.json"))
    raw = optional(file(".response.json"))
    record = optional(file(".json"))
    request = optional(file(".input.json")).get("request", {}) or optional(file(".request-wire.json"))
    evidence = {key: sha(file(key)) for key in SUFFIXES + (".json",) if file(key).is_file()}
    start = record.get("started_epoch")
    seconds = record.get("wall_seconds")
    end = record.get("finished_epoch") or (start + seconds if start is not None and seconds is not None else None)
    sampled = memory(interval(gpu, start, end), interval(host, start, end)) if start and end else memory([], [])
    usage = raw.get("usage", {})
    message = raw.get("choices", [{}])[0].get("message", {})
    timings = raw.get("timings", {})
    verified = bool(status.get("scorable") and raw and ready and record and status.get("usage") == usage
                    and usage.get("prompt_tokens") == ready.get("rendered_tokens")
                    and usage.get("prompt_tokens_details", {}).get("cached_tokens", 0) == 0
                    and record.get("status") == "complete" and record.get("finish_reason") == "stop"
                    and status.get("reasoning_state") != "cap-or-near-cap"
                    and not record.get("server_truncated")
                    and (not ready.get("prompt") or ready["rendered_sha256"] == digest(ready["prompt"]))
                    and ("token_ids" not in ready or len(ready["token_ids"]) == ready["rendered_tokens"])
                    and status.get("fingerprint") == record.get("fingerprint")
                    and (not file(".request-wire.json").exists() or read(file(".request-wire.json")) == request))
    return {
        "stage": stage(name, request), "artifacts": evidence, "execution_verified": verified,
        "attempted_generation": bool(record or raw or file(".input.json").exists()),
        "status": status.get("status", record.get("status", "interrupted")),
        "failure": status.get("error") or record.get("error"), "contract": record.get("response_contract"),
        "finish_reason": record.get("finish_reason"), "server_truncated": record.get("server_truncated"),
        "reasoning_state": status.get("reasoning_state"), "reasoning_tokens": record.get("reasoning_tokens"),
        "reasoning_basis": record.get("reasoning_token_basis"), "budget": status.get("utilization", {}).get("reasoning_budget"),
        "prompt_tokens": usage.get("prompt_tokens"), "generated_tokens": usage.get("completion_tokens"),
        "prompt_ms": timings.get("prompt_ms"), "generation_ms": timings.get("predicted_ms"),
        "cached_tokens": usage.get("prompt_tokens_details", {}).get("cached_tokens"),
        "seed": request.get("seed"), "temperature": request.get("temperature"),
        "limit": request.get("max_tokens"), "reserved_headroom": ready.get("reserved_headroom"),
        "request_sha256": digest(request), "rendered_sha256": ready.get("rendered_sha256"),
        "token_ids_sha256": digest(ready["token_ids"]) if "token_ids" in ready else None,
        "final_sha256": digest(message["content"]) if message.get("content") else None,
        "reasoning_sha256": digest(message["reasoning_content"]) if message.get("reasoning_content") else None,
        "started": start, "ended": end, "wall_seconds": seconds, "memory": sampled,
    }


def summarize(calls):
    def values(key):
        return [item[key] for item in calls if item[key] is not None]
    seconds = values("wall_seconds")
    measured_ms = [item for item in calls if item["generation_ms"] and item["generated_tokens"] is not None]
    speed = (1000 * sum(item["generated_tokens"] for item in measured_ms)
             / sum(item["generation_ms"] for item in measured_ms)) if measured_ms else None
    metrics = {
        "attempts": len(calls), "calls": sum(row["attempted_generation"] for row in calls),
        "execution_verified": sum(row["execution_verified"] for row in calls),
        "status": dict(Counter(values("status"))), "reasoning": dict(Counter(values("reasoning_state"))),
        "contract": dict(Counter(values("contract"))), "timed_calls": len(seconds),
        "call_seconds": round(sum(seconds), 3), "median_seconds": round(median(seconds), 3) if seconds else None,
        "prompt_tokens": sum(values("prompt_tokens")), "generated_tokens": sum(values("generated_tokens")),
        "reasoning_tokens": sum(values("reasoning_tokens")), "measured_reasoning_calls": len(values("reasoning_tokens")),
        "minimum_headroom": min(values("reserved_headroom"), default=None),
        "generation_tokens_per_second": round(speed, 3) if speed else None,
    }
    for key in ("peak_vram_mib", "peak_rss_gib", "peak_process_swap_gib", "peak_host_swap_gib", "min_host_available_gib"):
        readings = [item["memory"][key] for item in calls if item["memory"][key] is not None]
        metrics[key] = (min if key.startswith("min_") else max)(readings, default=None)
    return metrics


def measure(folder):
    gpu, host = samples(folder)
    runtime = optional(folder / "runtime.json")
    environment = optional(folder / "environment.json")
    ended = optional(folder / "finished.json")
    labels = {path.relative_to(folder).as_posix().removesuffix(suffix) for path in folder.rglob("*.json")
              for suffix in SUFFIXES if path.name.endswith(suffix)}
    calls = {label: transaction(folder, label, gpu, host) for label in sorted(labels)}
    if not calls:
        raise ValueError("no attempted requests in this run")
    start, end = environment.get("started_epoch"), ended.get("end_epoch")
    stages = sorted({record["stage"] for record in calls.values()})
    return {"model": runtime.get("model", {}).get("model"), "model_sha256": digest(runtime.get("model")),
            "revision": environment.get("revision"), "host_zone": HOST_ZONE.key, "api_usd": environment.get("api_usd"),
            "session_sha256": {name: sha(folder / name) for name in ("runtime.json", "environment.json",
                "loaded.json", "load.json", "study.json", "model.log", "host-memory.jsonl", "gpu-memory.csv",
                "finished.json") if (folder / name).is_file()},
            "load_seconds": optional(folder / "load.json").get("startup_seconds_including_weight_verification"),
            "elapsed_seconds_including_waits": round(end - start, 3) if start and end else None,
            "server_memory": memory(gpu, host), "summary": summarize(list(calls.values())),
            "stages": {stage: summarize([row for row in calls.values() if row["stage"] == stage]) for stage in stages},
            "requests": calls}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--out", type=Path, help="new JSON file outside the immutable run directory")
    args = cli.parse_args()
    report = measure(args.folder)
    if args.out:
        if args.out.resolve().is_relative_to(args.folder.resolve()):
            cli.error("select an output outside the run directory")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("xb") as stream:
            stream.write(canonical(report) + b"\n")
    print(json.dumps({k: report[k] for k in ("summary", "stages", "server_memory", "api_usd")}, indent=2))


if __name__ == "__main__":
    main()
