"""Freeze the unsealed 1214 research workloads, separately from their grading keys."""
import argparse
from collections import Counter
import json
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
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


MANIFEST = REPO / "benchmarks/reviewer-v8-cases-v2.json"
POLICY = REPO / "benchmarks/educational-quality-v1.json"
RUBRIC = REPO / "agent-context/q8-1214-rubric.md"
HISTORICAL = "historical-35-v2-1214-inputs"
DEVELOPMENT = "focused-development-v1"
PANELS = ("history", "compact", "fresh")
CORE = ("01", "02", "05", "16", "28")
COUNTS = {  # accepts, material, citation, primary calls
    "four": (2, 2, 0, 16), "twenty": (10, 7, 3, 66), "development": (20, 19, 1, 120),
    "historical": (30, 4, 1, 119), "core": (5, 4, 1, 34),
}
PINS = {
    # Exact user message strings, independent key, then A, B and C primary job maps.
    "four": (
        "383754b9916c09b480fc3e992571f07263d0a7210f5efb8b3406ef1e8c8f0ede",
        "acb51ea94b02f025eeb975e07732f9f290381c7c55508fe538de55583dda2aa5",
        "2a1cd86e738c05c788edb3ba8dff1bbc611e2bbdcf019d3bfad699dcfca3a41b",
        "be862fb64ed621d77e13841ccf24d6e24458ed4391d7fb18b874dcbee146aa87",
        "d14607b42d870b8a27d56b0de824286fd16b4619023f3903db30c94f77d64c4c",
    ),
    "twenty": (
        "6664a53d85963d808d8494c76ebe7e56cb4468dff43ffb5dd95f3b3d2b87cf57",
        "c2546959e1a98b11b99c35436516f14c6ce5282b5110bcb56e31a122c9e46055",
        "3d1accf0fe9cd159d2da49faf860229727815dac28f3b10fddf1d004412be39c",
        "7d8bcc5a11ba0c34ac7bedc071d30111924945c981f78884031418f614204007",
        "8581317421aa50aaf84e9612f3ee064df214be91d3d7b3c3cab94f09ba810b36",
    ),
    "development": (
        "d7e7cd0a32644b859c2bf4f9c101b7864dc67962d1b84a08d8006c1f423204c5",
        "40df11ca12f96083c3755946a829b11114329abef91c38338a1bd93f5ed3e1e8",
        "15571bf04e1127c19f56296607dd4514703aa67d7f3e5ac167f1525112d156a3",
        "44b2957c4fa535e5ac7eb73e1572ae57e8f23ef2e08471233031431ab2ba2089",
        "d4a24a6df0b87b2c55ecc47956ad51cdce6a1c1d463288da3e4bf81b90c516f3",
    ),
    "historical": (
        "be1c2fd457e24ba98a914d2164ebfe9edfa1a8766851851578e31c0d7192e38b",
        "71c285c8c523209b07c3711024c62125a597cccc0494dcd853be05c7d8e3c72a",
        "69e2ad17dacfd2d87c2c3f468f3dd92e9d4daf6132f94d86a0639fb11a2afdb6",
        "c911faa06ab293c397ad8d8d42f4209cc1e6cccceca70f22953d0a0b76cd05dd",
        "4d39ae239f796484c0fd37a0cfe9b9b423c69770d58055908f96a95e2b5a9d96",
    ),
    "core": (
        "4e8b37fddf9093602b711a8c3c3b6648da2dd832e5736667cda7882230272cd0",
        "3b3fd4ca9b5a87c333dc9b2800db5c96614199f4f302e41fdc79b98cc5194d2f",
        "a975072d54fee14db0efc0ac3a6b50d525de96e90fc3e4faddabdef539b3fa96",
        "953b1f485e15536b655bc02e94ad437ab9fd0dfdccf80f16225308f07fdfbb79",
        "67dc0402d6b242b90871f1951f4f993337b4b8c1272d9cbd6b4fc0816a076022",
    ),
}


def check_policy():
    if (digest(read(MANIFEST)) != "77b6862a22b0770cc188fe5a171cb93fe2d5ac9e349a5339f1fda5a14c50c4e9"
            or digest(read(POLICY)) != "5828f1ae39c9e10fe2720eee3cada24bbfdfb543fb2bba1aef7bda5e147ac4af"
            or sha(RUBRIC) != "6845118df0ba1c2bc6d2c6a583ed6c203652357ea48981124851ae3ec0b54a67"):
        raise ValueError("historical manifest, educational policy or independent grading rubric changed")


def check_packet(user):
    packet = json.loads(user["content"])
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
    if suite in {"four", "twenty"}:
        users, key = {}, {}
        for panel in PANELS:
            directory = archive / ARCHIVES["A"] / "panel" / panel
            requests = read(directory / "requests.json")
            for case, grade in sorted(read(directory / "grading-key.json").items()):
                label = f"{panel}/{case}"
                if suite == "twenty" or label in CASES:
                    users[label] = requests[f"{case}.recorded_facts"]["input"][1]
                    key[label] = grade
    elif suite == "development":
        commitment = read(REPO / "benchmarks/holistic-commitments.json")["development"]
        if digest(commitment) != "54373ae107de10d25ec16614c67ee68a250990a633015d5d3f986582b577dacf":
            raise ValueError("development commitment changed")
        packets, key = development_cases(archive / DEVELOPMENT, commitment)
        users = {label: messages_for(packet)[1] for label, packet in sorted(packets.items())}
    elif suite in {"historical", "core"}:
        users, key = (read(archive / HISTORICAL / name) for name in ("messages.json", "key.json"))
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
            if suite == "twenty" and arm in ARCHIVES:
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
