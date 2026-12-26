"""Separate prompt size, submitted references and measured generation time on the science screen.

Read only completed, independently graded arms. Mixed renderings are for
counting tokens locally and are never submitted or used as model answers.
"""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from analysis import integrated_report as report
from analysis.integrated_packet import PAIR
from analysis.integrated_pair import ARMS, measures
from briefgen.contracts import canonical, digest, read
from briefgen.reviewer_integrated import decide, messages, schema_for
from briefgen.runtime import sha
from scripts import research_q8_integrated as study
from scripts.research_q8_diagnostic_ledger import first_write


PREFLIGHT = "0f13e08d507bb041687db96ed6aed35cdd4c226faceee8e49fe624d3147d179b"
GENERATORS = {**ARMS, "science-packet": "648ca58c0495d6f7261821ae88dbd2737d4afbce",
              "science-packet-lesson": "24e947d34d090d354a5accc2ed8c1765a4835b7e"}


def parts(rev, tokenizer, recorded):
    """Change first the policy, then the schema, then the lesson's generated access lists."""
    bound, packet = (study.body(messages(rev, packet_evidence=mode), schema=schema_for(rev, packet_evidence=mode))
                     for mode in (False, True))
    if (recorded["revision"] != rev.revision or recorded["original"]["request_sha256"] != digest(bound)
            or recorded["packet"]["request_sha256"] != digest(packet)):
        raise ValueError("different original or intervention")
    middle = [packet["messages"][0], bound["messages"][1]]
    wires = [bound, {**bound, "messages": middle}, {**packet, "messages": middle}, packet]
    a, b, c, d = (study.offline_render(tokenizer, r)["tokens"] for r in wires)
    if (a, d) != (recorded["original"]["tokens"], recorded["packet"]["tokens"]):
        raise ValueError("different tokenization")
    return {"bound": a, "packet": d, "policy": a - b, "schema": b - c, "access_lists": c - d}


def projection(final, sizes, timing, tokenizer):
    """Linear estimate at the old call's rates. No prediction of what the model will generate."""
    def count(value):
        return len(tokenizer.encode(canonical(value).decode(), add_special_tokens=False).ids)

    answer = json.loads(final)
    old = count(answer)
    ids = sum(len(item.pop("grounds")) for item in answer["findings"])
    saved = old - count(answer)
    if timing["prompt_tokens"] != sizes["bound"] or timing["final_sha256"] != digest(final):
        raise ValueError("unmatched answer timing")
    return {"ground_ids": ids, "canonical_tokens_removed": saved,
            "estimated_prompt_ms_saved": timing["prompt_ms"] * (1 - sizes["packet"] / sizes["bound"]),
            "estimated_output_ms_saved": timing["generation_ms"] * saved / timing["generated_tokens"]}


def summary(grade, row, decision, timing):
    reading = grade["reading"]
    metrics = measures(grade, reading["actions"], row["required"])
    counts = row["counts"]
    if (timing["final_sha256"] != reading["final_sha256"] or timing["final_sha256"] != decision["final_sha256"]
            or timing["execution_verified"] != grade["execution"] or grade["actual"] != decision["decision"]
            or len(decision["items"]) != counts["retained"] or counts["proposals"] != metrics["proposals"]):
        raise ValueError("different grade, recorded actions or execution")
    return {**metrics, **{k: int(grade[k]) for k in report.grading.AXES},
            "invalid_actions": counts["retained"] - counts["valid"],
            "questions": len(decision.get("unresolved", [])), "withheld": int(grade["actual"] == "withhold"),
            "incomplete": int(grade["actual"] == "incomplete"), "copies": int("candidate" in decision),
            "at_reasoning_limit": int(timing["reasoning_state"] == "cap-or-near-cap"),
            **{k: timing[k] for k in ("prompt_tokens", "generated_tokens", "reasoning_tokens",
                                       "prompt_ms", "generation_ms", "wall_seconds")}}


def completed(archive, tokenizer, arm, pair, sizes, seen):
    version = GENERATORS[arm]
    worker = f"q8-1214-integrated-{arm}-{version[:7]}"
    folder = archive / "reports-1214" / worker
    scores, comparison, released = (read(folder / name) for name in
                                    ("scores.json", "comparison.json", "workstation-release.json"))
    panel = archive / worker / "panel"
    complete, spec = (read(panel / name) for name in ("complete.json", "experiment.json"))
    current, jobs, _ = study.prepare(archive, tokenizer, arm)
    inv = spec["inventory"]
    if (any(d["worker"] != worker or d["qualification_credit"] for d in (scores, comparison, released))
            or released["version"] != version or released["pin"] != digest(inv)
            or complete["experiment_sha256"] != digest(spec)
            or not released["complete_sha256"] == scores["complete_sha256"] == digest(complete)
            or comparison["grades"] != digest(scores) or scores["budget"] != complete["budget"]
            or any(current[k] != inv[k] for k in ("order", "sources", "renders"))
            or any(v != inv["config"].get(k) for k, v in current["config"].items()
                   if k not in ("implementation", "rubric_sha256"))
            or arm in ARMS and digest(scores) != pair["scores"][arm]):
        raise ValueError("different execution, inputs or scores")
    cases, rows, totals, responses = [], {}, Counter(), set()
    for i, segment in enumerate(complete["segments"], 1):
        directory = panel / f"session-{i:02}"
        for label in segment["order"]:
            source = inv["sources"][label]
            grade = scores["records"][label]
            wire, rev = jobs[label]
            timing = segment["metrics"]["requests"][label]
            audit = read(directory / f"{len(cases)+1:03}.receipt.json")["audit"]
            response = read(directory / f"{label}.response.json")
            if response["id"] != audit["raw_id"] or response["id"] in responses or response["id"] in seen:
                raise ValueError("a response was changed or reused")
            responses.add(response["id"])
            answer = response["choices"][0]["message"].get("content") or ""
            decision = read(directory / f"{label}.decision.json")
            if (source != pair["cases"][label]["source"] or grade["source"] != source
                    or wire != read(directory / f"{label}.request-wire.json")
                    or decide(rev, answer, execution=audit["execution"], comparisons=arm == "science-relations",
                              packet_evidence=arm not in ARMS) != decision):
                raise ValueError("different case, request or transaction")
            identity = report.grading.receipt_identity(source, audit, decision)
            cases.append((label, source, rev, answer, decision, audit, identity))
            values = summary(grade, comparison["cases"][label], decision, timing)
            totals.update(values)
            rows[label] = {"source": source, "actual": grade["actual"], "identity": identity,
                           "unnecessary_at": [a["location"] for a in grade["reading"]["actions"] if not a["warranted"]],
                           "counts": values}
            if arm == "science":
                key = f'{source["block"]}/{source["position"]}'
                rows[label]["projection"] = projection(answer, sizes[key], timing, tokenizer)
    if (list(rows) != inv["order"] or sorted(responses) != complete["raw_ids"]
            or report.grading.publication(archive, worker, cases, read(folder / "notes.json")) != scores
            or report.comparison(archive, cases, scores) != comparison):
        raise ValueError("independent assessment did not reproduce")
    seen.update(responses)
    return {"worker": worker, "scores": digest(scores), "release": digest(released),
            "budget": complete["budget"], "totals": dict(totals), "cases": rows}


def compare(archive, tokenizer, through):
    root, manifest, _ = study.baseline(archive)
    pair, previous = (read(root.parent / name) for name in ("integrated-pair-v1.json", "integrated-packet-v1.json"))
    if digest(pair) != PAIR or digest(previous) != PREFLIGHT:
        raise ValueError("different reference studies")
    sizes, arms, seen = {}, {}, set()
    for block, n in (("historical", 33), ("matched", 18), ("development", 40), ("premises-437", 16), ("transfer", 26)):
        positions = [(block, i) for i in range(1, n + 1)]
        bank = study.authored(root, positions) if block == "transfer" else study.originals(root, manifest, positions)
        for ref, rev in bank:
            key = f'{block}/{ref["position"]}'
            sizes[key] = parts(rev, tokenizer, previous["cases"][key])
    if sizes.keys() != previous["cases"].keys() or through not in GENERATORS:
        raise ValueError("incomplete input panel")
    for arm in GENERATORS:
        arms[arm] = completed(archive, tokenizer, arm, pair, sizes, seen)
        if arm == through:
            break
    return {"code": sha(Path(__file__)), "original_pair": PAIR, "preflight": PREFLIGHT,
            "prompt_breakdown": sizes, "studies": arms, "model_calls": 0, "qualification_credit": 0}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for field in ("archive", "tokenizer", "out"):
        parser.add_argument("--" + field, type=Path, required=True)
    parser.add_argument("--through", required=True, choices=GENERATORS)
    args = parser.parse_args()
    record = compare(args.archive, study.upstream(args.tokenizer), args.through)
    if not args.out.exists():
        first_write(args.out, record)
    if record != read(args.out):
        raise ValueError("result changed")
    print(digest(record))
    print("All prompts:", sum((Counter(v) for v in record["prompt_breakdown"].values()), Counter()))
    baseline = record["studies"]["science"]["cases"].values()
    print("Original calls at unchanged rates:", sum((Counter(v["projection"]) for v in baseline), Counter()))
    for name, arm in record["studies"].items():
        print(name, arm["totals"])
