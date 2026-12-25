"""Read the old diagnostic sessions and archived kernel counters without running a model."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from briefgen.contracts import digest, read
from briefgen.runtime import sha
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_integrated import PUBLICATION, baseline


SYSTEM = "e91b860acddc17ff2782b3a42350789caa019d6fe550c9683d6a16fd43935625"


def utc(date):
    return datetime.fromisoformat(date["date"] + "T" + date["time"]).replace(tzinfo=timezone.utc).timestamp()


def characterize(rows, series):
    """Locate the first crossing of one quarter of the process limit, relative to startup."""
    if not rows or any(b["epoch"] <= a["epoch"] for a, b in zip(rows, rows[1:])):
        raise ValueError("incomplete or unordered host trace")
    start, end = rows[0], rows[-1]
    def peak(seconds):
        return max(s["VmSwap"] for s in rows if s["epoch"] - start["epoch"] <= seconds)

    values = {"seconds": end["epoch"] - start["epoch"], "count": len(rows),
              "process_swap_peak_kib": peak(float("inf")), "four_hour_peak_kib": peak(4 * 3600),
              "six_hour_peak_kib": peak(6 * 3600),
              "min_available_kib": min(s["MemAvailable"] for s in rows),
              "major_faults": end["process_major_faults"] - start["process_major_faults"],
              "host_write_pages": end["pswpout"] - start["pswpout"]}
    if "Pss_Anon" in start and "Pss_Anon" in end:
        values["process_delta_kib"] = {k: end[k] - start[k] for k in
                                       ("Pss_Anon", "Pss_File", "VmSwap", "VmData") if k in end and k in start}
    first = next((i for i, r in enumerate(rows) if r["VmSwap"] > 256 * 1024), None)
    if first is None:
        return values
    crossing = rows[first]
    values.update(first_epoch=crossing["epoch"], crossing_seconds=crossing["epoch"] - start["epoch"],
                  first_kib=crossing["VmSwap"], previous_kib=rows[first-1]["VmSwap"] if first else None)
    for a, b in zip(series, series[1:]):
        left, right = utc(a["timestamp"]), utc(b["timestamp"])
        if left < crossing["epoch"] <= right:
            if not start["epoch"] <= left < right <= end["epoch"]:
                raise ValueError("system interval crosses a process boundary")
            values["system_interval"] = {
                "from": a["timestamp"], "to": b["timestamp"],
                "change_kib": {key: b["memory"][key] - a["memory"][key]
                               for key in ("anonpg", "cached", "avail", "commit")},
                "rates": {**b["swap-pages"], **b["paging"]}}
            break
    return values


def monitor(rows, pid, interrupted):
    """The independent safety trace begins before model load and includes startup peaks."""
    if not rows or any(b["epoch"] <= a["epoch"] for a, b in zip(rows, rows[1:])):
        raise ValueError("incomplete or unordered safety trace")
    alarms = [(i, s["hazard"]) for i, s in enumerate(rows) if s["hazard"]]
    if alarms != ([(len(rows)-1, "excess swap")] if interrupted else []):
        raise ValueError("unexpected safety stop")
    process = [s for s in rows if "VmSwap" in s]
    if {s["pid"] for s in process} != {pid}:
        raise ValueError("wrong process in safety trace")
    return {"samples": len(rows), "process_samples": len(process), "process_swap_peak_kib": max(
        s["VmSwap"] for s in process), "four_hour_peak_kib": max(
        s["VmSwap"] for s in process if s["epoch"] - rows[0]["epoch"] <= 4*3600)}


def analyze(archive):
    root, workload, _ = baseline(archive)
    sources = root.parent / "integrated-memory-v1"
    system = read(sources / "system.json")
    published = root.parent / "diagnostic-v3"
    pub = read(published / "publication.json")
    if digest(system) != SYSTEM:
        raise ValueError("changed kernel evidence")
    for worker, expected in pub["raw_workers"].items():
        files = index_files(archive / worker)
        if len(files) != expected["files"] or digest(files) != expected["sha256"]:
            raise ValueError("changed diagnostic archive")
    sessions = {}
    for block in workload["blocks"]:
        relative = block + "/accounting.json"
        if sha(published / relative) != pub["reports"][relative]:
            raise ValueError("changed segment accounting")
        for segment in read(published / relative)["segments"]:
            folder = archive / segment["run"] / "panel" / block
            path = folder / "host-memory.jsonl"
            samples = [json.loads(s) for s in path.read_text().splitlines()]
            info = characterize(samples, system["statistics"])
            info["host_sha256"] = sha(path)
            info["interrupted"] = "failed_attempt" in segment
            guard = folder.with_suffix(".safety.jsonl")
            info["safety"] = monitor([json.loads(s) for s in guard.read_text().splitlines()],
                                     segment["session"]["pid"], info["interrupted"])
            info["safety_sha256"] = sha(guard)
            info["libraries"] = digest(read(folder / "runtime.json")["libraries"])
            info["inference_libraries"] = read(folder / "loaded.json")["inference_libraries"]
            sessions[str(folder.relative_to(archive))] = info
    return {"archive": PUBLICATION, "system": SYSTEM, "sessions": sessions,
            "code": sha(Path(__file__)), "model_calls": 0, "qualification_credit": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = analyze(args.archive)
    if args.out:
        if args.out.exists():
            if read(args.out) != result:
                raise ValueError("changed memory report")
        else:
            first_write(args.out, result)
    print(digest(result), len(result["sessions"]))
    for label, session in result["sessions"].items():
        print(label, session["four_hour_peak_kib"], session["process_swap_peak_kib"],
              session.get("crossing_seconds"), session.get("system_interval", {}).get("change_kib"))
