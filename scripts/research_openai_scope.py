"""Educational scope ablation on the retained Astra R1 holistic pair."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import time

from briefgen.contracts import digest, read, save
from briefgen.educational_quality import active_ref
from scripts.inspect_openai_r1 import standard_cost
from scripts.research_openai_r1 import INPUT_RESERVE, MODEL, OUTPUT_LIMIT, credential, estimate, final_text, payload_for, request


BUDGET = 4_000_000  # USD millionths
INSTRUCTION = (
    "Review the complete brief for its stated audience and the original topic question and learning objective. "
    "The generated research assignment is planning context, not a set of additional requirements. "
    "The delivery target describes the eventual video, not the length of this brief.\n\n"
    "Would a reasonable learner leave with a factually wrong or materially misleading understanding? "
    "Require a material correction if a statement, explanation, generalization, or worked result is wrong "
    "at the scope taught, or if an unstated assumption can change the conclusion. Read each statement in "
    "context, but do not let repetition excuse an error or serve as evidence. Accept sound simplifications, "
    "ordinary inferences, and omitted details that do not change the lesson.\n\n"
    "Check source attribution separately. If a claim is sound but its support is in a retained excerpt "
    "not authorized for that claim, require citation-only repair and name the binding to change. Do not "
    "silently use uncited evidence or treat your own knowledge as something an excerpt states. Withhold "
    "if a material issue genuinely cannot be resolved. Otherwise accept.\n\n"
    "Give one disposition. For each required change, identify the exact statement, the decisive evidence "
    "or missing condition, the effect on the learner or the citation defect, and the smallest sufficient "
    "correction. Do not list optional improvements."
)
PAIRS = {("28", "flawed"), ("28", "accepted")}


def freeze(prior):
    keys = read(prior / "grading-key.json")
    requests = read(prior / "requests.json")
    captures = read(prior / "summary.json")["captures"]
    selected = [(label, row) for label, row in keys.items() if row["arm"] == "holistic" and active_ref(row)]
    if len(selected) != len(PAIRS) or {(row["topic"], row["variant"]) for _, row in selected} != PAIRS:
        raise ValueError("scope experiment requires the retained R1 holistic pair")
    jobs, grading = {}, {}
    for i, (label, row) in enumerate(selected, 1):
        original = requests[label]
        messages = original["input"]
        if (not captures[label]["scorable"] or captures[label]["model"] != MODEL
                or digest(messages) != row["messages_sha256"]
                or original != payload_for(messages, OUTPUT_LIMIT)
                or [message["role"] for message in messages] != ["system", "user"]):
            raise ValueError("R1 baseline differs from the approved configuration")
        case = f"scope-{i:02d}"
        jobs[case] = {**original, "input": [{**messages[0], "content": INSTRUCTION}, messages[1]]}
        grading[case] = {**row, "baseline": label, "unchanged_user_sha256": digest(messages[1])}
    return jobs, grading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    jobs, grading = freeze(args.prior)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", grading)
    key = credential()
    counts = {}
    for case, payload in jobs.items():
        _, count = request("responses/input_tokens", {k: payload[k] for k in ("model", "input", "reasoning")}, key)
        counts[case] = count["input_tokens"]
    reserve = sum(estimate(n, OUTPUT_LIMIT) + INPUT_RESERVE * n for n in counts.values())
    if reserve > BUDGET or max(counts.values()) > 272_000:
        raise ValueError("scope panel cannot fit the approved Standard tier budget")
    save(args.out / "reservation.json", {"limit_microusd": BUDGET, "reserved_microusd": reserve,
                                        "counted_input_tokens": counts})
    print(f"reserved ${reserve / 1e6:.2f} for {len(jobs)} first attempts; no retries", flush=True)

    def capture(case):
        started = time.monotonic()
        reserved = estimate(counts[case], OUTPUT_LIMIT)
        save(args.out / f"{case}.submitted.json", {"reserved_microusd": reserved})
        try:
            request_id, raw = request("responses", jobs[case], key)
        except Exception as error:
            row = {"status": "transport_error", "error_type": type(error).__name__, "scorable": False,
                   "unreconciled_microusd": reserved}
        else:
            save(args.out / f"{case}.response.json", raw)
            usage = raw.get("usage") or {}
            row = {"status": raw.get("status"), "request_id": request_id, "model": raw.get("model"),
                   "usage": usage, "scorable": raw.get("status") == "completed"
                   and raw.get("model") == MODEL and raw.get("reasoning", {}).get("effort") == "high"
                   and bool(usage.get("output_tokens_details", {}).get("reasoning_tokens"))
                   and bool(final_text(raw).strip())}
            if usage:
                row["generation_microusd"] = standard_cost(usage)
            else:
                row["unreconciled_microusd"] = reserved
        row["wall_seconds"] = round(time.monotonic() - started, 3)
        save(args.out / f"{case}.capture.json", row)
        print(case, row["status"], row["scorable"], flush=True)
        return row

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(zip(jobs, pool.map(capture, jobs), strict=True))
    save(args.out / "summary.json", {"captures": results, "attempted": len(results),
                                    "scorable": sum(row["scorable"] for row in results.values()),
                                    "generation_microusd": sum(row.get("generation_microusd", 0) for row in results.values()),
                                    "unreconciled_microusd": sum(row.get("unreconciled_microusd", 0) for row in results.values())})


if __name__ == "__main__":
    main()
