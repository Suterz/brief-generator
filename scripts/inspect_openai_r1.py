"""Derive focused dispositions and metered cost without making API requests."""
import argparse
from pathlib import Path
import json

from briefgen.contracts import digest, read, save
from briefgen.educational_quality import active_ref
from briefgen.runtime import sha
from scripts.research_fixed_findings import decide, parse_findings, with_fragments
from scripts.research_openai_r1 import final_text


def standard_cost(usage):
    details = usage.get("input_tokens_details") or {}
    cached = details.get("cached_tokens") or 0
    writes = details.get("cache_write_tokens") or 0
    twelve_hour = (details.get("cache_write_tokens_details") or {}).get("ttl_12h_tokens") or 0
    regular = usage["input_tokens"] - cached - writes
    if regular < 0 or twelve_hour > writes:
        raise ValueError("unreconciled input usage")
    return 8 * regular + .4 * cached + 10 * (writes - twelve_hour) + 20 * twelve_hour + 40 * usage["output_tokens"]


def inspect(panel):
    key = read(panel / "grading-key.json")
    if not all(map(active_ref, key.values())):
        raise ValueError("archival panel is outside active evaluation")
    requests = read(panel / "requests.json")
    reservation = read(panel / "reservation.json")
    captures = read(panel / "summary.json")["captures"]
    if set(key) != set(requests) or set(key) != set(captures):
        raise ValueError("response inventory does not match frozen R1")
    original = {row["bundle_sha256"]: json.loads(requests[label]["input"][1]["content"])
                for label, row in key.items() if row["arm"] == "holistic"}
    briefs = {}
    costs = {"smoke": standard_cost(read(panel / "smoke.json")["response"]["usage"]),
             "benchmark": 0, "unreconciled_reserve": 0}
    for label, row in key.items():
        messages = requests[label]["input"]
        if digest(messages) != row["messages_sha256"]:
            raise ValueError(f"{label}: frozen message fingerprint mismatch")
        capture = captures[label]
        brief = briefs.setdefault(row["bundle_sha256"], {
            "topic": row["topic"], "variant": row["variant"], "expected": row["expected"], "focused": {},
        })
        entry = {"label": label, "verified": capture.get("scorable", False), "status": capture["status"],
                 "wall_seconds": capture["wall_seconds"], "usage": capture.get("usage") or {}}
        if entry["usage"]:
            costs["benchmark"] += standard_cost(entry["usage"])
        else:
            costs["unreconciled_reserve"] += read(panel / f"{label}.submitted.json")["reserved_microusd"]
        path = panel / f"{label}.response.json"
        if path.is_file():
            entry["response_sha256"] = sha(path)
            entry["final"] = final_text(read(path))

        if row["arm"] == "holistic":
            brief["holistic"] = entry
            continue
        entry["findings"] = []
        if entry["verified"]:
            packet = json.loads(messages[1]["content"])
            fragments = None
            if any("fragments" in item for item in packet["retained_excerpts"]):
                raw_packet = original[row["bundle_sha256"]]
                rendered, fragments = with_fragments(raw_packet)
                if rendered != packet:
                    raise ValueError(f"{label}: source fragments differ from reconstructed original")
                packet = raw_packet
            try:
                entry["findings"] = parse_findings(entry["final"], packet, fragments=fragments)
            except ValueError as error:
                entry.update(verified=False, validation_error=str(error))
        brief["focused"][row["task"]] = entry
    for brief in briefs.values():
        brief["focused_disposition"] = decide(brief["focused"].values())
    costs["measured_total"] = costs["smoke"] + costs["benchmark"]
    costs["preflight_reserve"] = reservation["reserved_microusd"]
    return {"briefs": briefs, "cost_microusd": costs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    save(args.out, inspect(args.panel))


if __name__ == "__main__":
    main()
