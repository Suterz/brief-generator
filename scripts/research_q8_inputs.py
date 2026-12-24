"""Freeze the unsealed 1214 research workloads, separately from their grading keys."""
import argparse
from collections import Counter
import json
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.educational_quality import ACTIVE_MANIFEST, ACTIVE_SHA, active_ref
from briefgen.runtime import sha
from scripts.research_benchmark_scope import check_active_packet
from scripts.fetch_deepseek_1214 import METADATA
from scripts.research_capacity import development_cases
from scripts.research_holistic import frozen_cases, messages_for
from scripts.research_local_task_transfer import CONTEXT, final_text
from scripts.research_q8_capture import body, check_render, expected_text, requested_effort
from scripts.research_q8_crossover import ARCHIVES, CASES, REPO
from scripts.research_q8_json_gate import task_plan as integrated
from scripts.research_q8_json_roles import parse_role, result_targets
from scripts.research_q8_plain import claims, plain_plan
from scripts.research_q8_single_brief import parse, task_plan
from scripts.research_task_architecture import SCOPES


MANIFEST = ACTIVE_MANIFEST
POLICY = REPO / "benchmarks/educational-quality-v1.json"
RUBRIC = REPO / "agent-context/q8-1214-rubric.md"
HISTORICAL = "historical-35-v2-1214-inputs"
DEVELOPMENT = "focused-development-v1"
PANELS = ("history", "compact", "fresh")
CORE = ("02", "05", "16", "28")
COUNTS = {  # accepts, material, citation, primary calls
    "controls": (1, 1, 0, 8), "matched": (9, 6, 3, 58), "development": (20, 19, 1, 120),
    "historical": (29, 3, 1, 111), "core": (4, 3, 1, 26),
}
PINS = {
    # Exact user message strings, independent key, then A, B and C primary job maps.
    "controls": (
        "1fd5dc40795ee46b64a35e7006b89506d93fc19a3686e7b2ea722f0916830151",
        "0473a21dde5f0d8ae6536134cfe23b969b5aa0c94d0b540bc036cec63d520a70",
        "72798e437409ab1203b14c8f55e86251318a74445bd6cadeb3c607ec3a931a97",
        "0da3ea16d4e808121e50048ae31b06e41b8aa380ce13a0fda27b9058004ccf5a",
        "4cb01cb345153251d9e3f8888960f564b19b9f8058edf55b95860951c022d8ef",
    ),
    "matched": (
        "394dc77fbf9c2a2b92bf93f5b17ec8c7858417be7cd1241500a8783c5ffaf891",
        "7a457f59dd8d3a9afcb5e28ea7d61c575f996095e8487c026067ad7bc1cf3748",
        "040c764e15e0d328b968f37b9eba1ef9cfe94f25c2fe8c8dd27fef3745b08558",
        "88839945077f5063a2b79cdf39faa3b4738524d31eaad1ef49214b63ac3d9446",
        "8b24ab1d5f8b1b0efb2dd800058d0214090c0b03605b95752ce5ce91c9109315",
    ),
    "development": (
        "d7e7cd0a32644b859c2bf4f9c101b7864dc67962d1b84a08d8006c1f423204c5",
        "40df11ca12f96083c3755946a829b11114329abef91c38338a1bd93f5ed3e1e8",
        "15571bf04e1127c19f56296607dd4514703aa67d7f3e5ac167f1525112d156a3",
        "44b2957c4fa535e5ac7eb73e1572ae57e8f23ef2e08471233031431ab2ba2089",
        "d4a24a6df0b87b2c55ecc47956ad51cdce6a1c1d463288da3e4bf81b90c516f3",
    ),
    "historical": (
        "52a121933ba350013260029cc3e19380f27c8dc9fb0ecd23e951ab822e599f51",
        "1cac808eb193fe8b5017419923562a6ebc058deb0da9778b546bc41329dff5c7",
        "9474efcbf61d72231a2700d435579f065d8d4e6fb4c3a22535a5cb1892a20718",
        "745ce52334a85a176989774a3876980d167096f29acdab76e14e5e1629376f10",
        "a756a14a6cec7f43e65b04988be177be7c753e608863488e166b3b4ce7db2a3f",
    ),
    "core": (
        "ca2b0017cb941a0e355c45f591c6354b2bbb57a61fbf33f058d0eddfc8e45e6d",
        "56f3fc41125e2b2e9ed5c9e272ee4e5df87caea658252851119c21ceb043f466",
        "87ebdef2cedb601b47e8d5ebd274590709382953ec84fa4c11a46813a7f27873",
        "533f3a78289a446f4a0809784136220cbd23bdd53de50904522a0e7e182ebd71",
        "cc8965e3d06f43108b9b119a023a25fe51421b3e739d01e7d72c2beb032fd856",
    ),
}


def check_policy():
    if (digest(read(MANIFEST)) != ACTIVE_SHA
            or digest(read(POLICY)) != "5828f1ae39c9e10fe2720eee3cada24bbfdfb543fb2bba1aef7bda5e147ac4af"
            or sha(RUBRIC) != "cc06434848476408ca8ac97d3277eda5b4f05fe464c8a43cb07eece2b9a013d3"
            or sha(REPO / "agent-context/q8-1214-direct-rubric.md") !=
            "7b8638d112243b9427e9ba2a76fce361ac47e5d77dfc8a3181a9bf32bd5cbf53"):
        raise ValueError("historical manifest, educational policy or independent grading rubric changed")


def check_packet(user):
    packet = json.loads(user["content"])
    check_active_packet(packet)
    if (user["role"] != "user" or set(packet) != {"original_request", "assignment", "complete_brief",
            "citation_map", "retained_excerpts", "checked_calculations", "material_roles", "evidence_rule"}
            or not all(packet["original_request"][k] for k in ("question", "objective", "audience"))
            or not claims(packet)):
        raise ValueError("expected a complete, unlabeled, single-brief packet")
    excerpts = packet["retained_excerpts"]
    ids = {r["id"] for r in excerpts}
    if len(ids) != len(excerpts) or not all(r["quote"].strip() for r in excerpts):
        raise ValueError("ambiguous or missing retained evidence")
    available = ids | packet["checked_calculations"].keys()
    for binding in packet["citation_map"].values():
        if not set().union(*binding.values()) <= available:
            raise ValueError("citation refers outside the brief's own evidence")
    return packet


def cohort(archive, suite, *, originals=None):
    """Return exact messages and a separate grading inventory. Live historical runs recheck snapshots."""
    check_policy()
    if suite in {"controls", "matched"}:
        users, key = {}, {}
        for panel in PANELS:
            directory = archive / ARCHIVES["A"] / "panel" / panel
            requests = read(directory / "requests.json")
            for case, grade in sorted(read(directory / "grading-key.json").items()):
                label = f"{panel}/{case}"
                if active_ref(grade) and (suite == "matched" or label in CASES):
                    users[label] = requests[f"{case}.recorded_facts"]["input"][1]
                    key[label] = grade
    elif suite == "development":
        commitment = read(REPO / "benchmarks/holistic-commitments.json")["development"]
        if digest(commitment) != "54373ae107de10d25ec16614c67ee68a250990a633015d5d3f986582b577dacf":
            raise ValueError("development commitment changed")
        packets, key = development_cases(archive / DEVELOPMENT, commitment)
        users = {label: messages_for(packet)[1] for label, packet in sorted(packets.items())}
    elif suite in {"historical", "core"}:
        archived, index = (read(archive / HISTORICAL / name) for name in ("messages.json", "key.json"))
        key = {k: ref for k, ref in index.items() if active_ref(ref)}
        users = {k: archived[k] for k in key}
        if originals is not None:
            packets, labels = frozen_cases(originals, read(MANIFEST), "all")
            if users != {k: messages_for(v)[1] for k, v in packets.items()} or key != labels:
                raise ValueError("freshly verified historical snapshots differ from frozen messages")
        selected = sorted(k for k in users if suite == "historical" or key[k]["topic"] in CORE)
        users = {k: users[k] for k in selected}
        key = {k: key[k] for k in selected}
    else:
        raise ValueError("unknown research suite")
    counts = Counter(row["expected"] for row in key.values())
    if (users.keys() != key.keys() or (digest(users), digest(key)) != PINS[suite][:2]
            or (counts["accept"], counts["material_correction"], counts["citation_repair"]) != COUNTS[suite][:3]):
        raise ValueError(f"{suite}: frozen messages or independent labels changed")
    for user in users.values():
        check_packet(user)
    return users, key


def instructions(arm, users):
    if arm == "A":
        return task_plan(users)
    if arm == "B":
        return integrated(users, reference_37d9bf9=True)
    if arm == "C":
        return plain_plan(users)
    raise ValueError("unknown research arm")


def primary(suite, arm, users):
    jobs, assignment = instructions(arm, users)
    if (digest(users) != PINS[suite][0] or digest(jobs) != PINS[suite][2 + "ABC".index(arm)]
            or len(jobs) != COUNTS[suite][3] or list(assignment) != list(users)):
        raise ValueError(f"{suite}/{arm}: scientific job inventory changed")
    for case, user in users.items():
        brief = json.loads(user["content"])["complete_brief"]
        worked = any(brief[k] is not None for k in ("example", "transfer"))
        if assignment[case] != [role for role in SCOPES if role != "applications" or worked]:
            raise ValueError("missing or extraneous responsibility")
        for role in assignment[case]:
            job = jobs[f"{case}.{role}"]
            if (job["input"][1:] != [user] or job["input"][0]["role"] != "system"
                    or Path(case).name in json.dumps(job)):
                raise ValueError("label exposed, multiple packets or abbreviated input")
    return jobs, assignment


def parsed(arm, role, job, status, text):
    packet = json.loads(job["input"][1]["content"])
    if arm == "A":
        return parse(role, status, text, packet)
    if arm == "B":
        application = role == "applications"
        return parse_role(text, status, packet, role, premise_quote=application,
                          targets=result_targets(packet) if application else None, submitted_schema=job["schema"])
    raise ValueError("plain science must be independently inventoried before extraction")


def reproduce(archive, arm, jobs):
    """Compare primary inputs and replay both original parsers, including their failed records."""
    folder = archive / ARCHIVES[arm] / "panel"
    results = {s: read(folder / s / "task-results.json") for s in PANELS}
    verified = 0
    for label, job in jobs.items():
        case, role = label.rsplit(".", 1)
        suite, name = case.split("/")
        status = read(folder / f"{label}.verification.json")
        task = parsed(arm, role, job, status, final_text(folder, label))
        if (read(folder / f"{label}.input.json")["request"] != body(job["input"], schema=job.get("schema"))
                or canonical(task) != canonical(results[suite][name]["tasks"][role])):
            raise ValueError(f"{arm}/{label}: original request or result differs")
        verified += task["verified"]
    return {"reproduced": len(jobs), "originally_verified": verified}


def offline_render(tokenizer, request):
    text = expected_text(request, False)
    ids = tokenizer.encode(text, add_special_tokens=False).ids
    ready = {"prompt": text, "rendered_sha256": digest(text), "token_ids": ids, "rendered_tokens": len(ids),
             "rendered_reasoning_effort": requested_effort(request, False),
             "effective_context": CONTEXT, "completion_limit": request["max_tokens"],
             "reserved_headroom": CONTEXT - request["max_tokens"] - len(ids)}
    check_render(ready, request, False)
    return {"prompt_sha256": digest(text), "tokens": len(ids), "token_ids_sha256": digest(ids),
            "reserved_headroom": ready["reserved_headroom"]}


def inventory(archive, tokenizer=None, *, originals=None):
    report = {}
    for suite in COUNTS:
        users, key = cohort(archive, suite, originals=originals)
        rows = {"messages": digest(users), "key": digest(key), "cases": list(users),
                "balance": dict(Counter(v["expected"] for v in key.values())), "arms": {}}
        for arm in "ABC":
            jobs, roles = primary(suite, arm, users)
            entry = {"jobs": digest(jobs), "primary_calls": len(jobs), "responsibilities": digest(roles)}
            if suite == "matched" and arm in ARCHIVES:
                entry["control"] = reproduce(archive, arm, jobs)
            if tokenizer is not None:
                sizes = {k: offline_render(tokenizer, body(v["input"], schema=v.get("schema")))
                         for k, v in jobs.items()}
                entry["renders"] = sizes
                entry["minimum_headroom"] = min(v["reserved_headroom"] for v in sizes.values())
            rows["arms"][arm] = entry
            print(suite, arm, len(jobs), "primary", entry.get("control", ""), entry.get("minimum_headroom", ""))
        report[suite] = rows
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--originals", type=Path, help="workstation root for fresh historical snapshot verification")
    cli.add_argument("--tokenizer", type=Path, help="optional pinned upstream tokenizer.json for CPU sizing")
    cli.add_argument("--out", type=Path, help="new offline inspection receipt")
    args = cli.parse_args()
    tok, report = None, {"policy": digest(read(POLICY)), "rubric": sha(RUBRIC)}
    if args.tokenizer:
        from tokenizers import Tokenizer, __version__
        if sha(args.tokenizer) != METADATA["tokenizer.json"]:
            raise ValueError("expected the original 1214 vocabulary")
        tok = Tokenizer.from_file(str(args.tokenizer))
        report.update(tokenizers=__version__, tokenizer_sha256=sha(args.tokenizer))
    report["suites"] = inventory(args.archive, tok, originals=args.originals)
    if args.out:
        with args.out.open("xb") as stream:
            stream.write(canonical(report) + b"\n")


if __name__ == "__main__":
    main()
