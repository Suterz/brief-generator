"""Freeze only the authorized unsealed diagnostic packets, grading keys and render identities."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from briefgen.contracts import canonical, digest, read, save
from briefgen.educational_quality import ACTIVE_SHA, RETIRED_MESSAGES
from briefgen.runtime import sha
from scripts import research_q8_diagnostic_cases as cases, research_q8_direct as direct
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_q8_capture import body
from scripts.research_q8_inputs import check_packet, offline_render
from scripts.research_q8_protocol import implementation, plan
from scripts.research_q8_qualification import NONREUSE, reference
from scripts.research_q8_scoring import required


PROTOCOL = "DirectDiagnostic/1"
INVENTORY = "diagnostic-v3-inventory"
BLOCKS = {
    # name: seed, primary calls, total prompt tokens, ordered request hash
    "matched": (437, 58, 131907, "29430191f43714b1e0a056c6f1fd18f23bd2a8d83222901e7b005059a461c071"),
    "development": (437, 120, 199709, "6080baaa145eba6c71226898950697f50b7c64d8f96ec47f2ca23b210b70a76b"),
    "premises-437": (437, 16, 34193, "4da630711e36045a8953578efaca092ccaba0e12f3da8fd3b33cfe147307adb6"),
    "premises-1437": (1437, 16, 34193, "f6fa26a7e5c199cd1da5e5e858be3aa5775651a5cb87f02e2ffb31c60585bfd7"),
    "historical": (437, 111, 671859, "2142b04ba77fa981e74b44097c5e8690a1afb2576ce3cdbfc22c5ece4a7d6d72"),
}
MATRIX = (
    "cb65307b46c743d136f89f528cb41200ba71818d8a0983e8606a8ba23401845b",
    "8ac4661e7221109cb84f001a641555401752e1974621d7b17d08e498198b0f43",
    "993df35ece8ad0d3cf844a89f796aae6247809fb644d0462c45b150a2f4601e4",
)
PREVIOUS = "70009770caa8e01c0c1e6aa42bfa0331f5aa37d3552555c3f3f8af1b3d95e7f3"
SHARDS = "216ed5e8f9b0d20cfb7aa27e68a74d079d249e4acc5ac90bb74440b00a2fff04"
LIMITS = {"primary": 321, "conditional": 48, "model_seconds": 48 * 3600, "api_usd": 0, "retries": 0}


def index_files(folder):
    return {p.relative_to(folder).as_posix(): sha(p) for p in sorted(folder.rglob("*")) if p.is_file()}


def batch(archive, block, matrix, *, originals=None):
    """Reuse the original role constructors, responsibility assignment, schemas and writer policy."""
    seed = BLOCKS[block][0]
    if block.startswith("premises-"):
        users, key = matrix
        jobs, roles = direct.jobs_for(users, applications_only=True)
        if (digest(users), digest(key), digest(jobs)) != MATRIX:
            raise ValueError("cross-topic messages, key or jobs changed")
        config = {"model": MODEL, "arm": direct.ARM, "suite": "premises", "stage": "applications",
                  "seed": seed, "roles": roles, "case_order": list(users), "rubric": sha(direct.RUBRIC),
                  "messages_sha256": digest(users), "key_sha256": digest(key), "jobs_sha256": digest(jobs),
                  "implementation": implementation(), "retries": 0, "citation_rereview": False}
    else:
        config, users, key, jobs = plan(archive, block, direct.ARM, originals=originals)
    config.update(protocol=PROTOCOL, block=block, qualification_credit=0, write_single=False)
    if (config["seed"] != seed or config["case_order"] != list(users) or config["retries"] != 0
            or config["citation_rereview"] != (block == "historical") or "presentation" in config):
        raise ValueError("unexpected diagnostic configuration")
    return config, users, key, jobs


def render_batch(block, values, tokenizer, prior):
    config, users, key, jobs = values
    seed, calls, tokens, ordered = BLOCKS[block]
    base = prior.get("twenty" if block == "matched" else block)
    if base:
        original = base["config"]
        if (list(users) != [k for k in original["case_order"] if k in users]
                or any(config["roles"][k] != original["roles"][k] for k in users) or original["seed"] != seed):
            raise ValueError("original case order, seed or responsibilities changed")
    elif config["suite"] != "premises":
        raise ValueError("no archived render inventory")
    requests, renders = {}, {}
    for case, user in users.items():
        packet = check_packet(user)
        if digest(user) in RETIRED_MESSAGES or not required(key[case]).keys() <= packet["citation_map"].keys():
            raise ValueError("invalid diagnostic packet or target")
        for role in config["roles"][case]:
            name = f"{case}.{role}"
            label = name.replace("/", ".")
            job = jobs[name]
            request = body(job["input"], schema=job["schema"], seed=seed)
            if (job["input"] != [{"role": "system", "content": direct.instruction(role)}, user]
                    or job["schema"] != direct.schema_for(packet, role)
                    or Path(case).name.encode() in canonical(request) or label in requests):
                raise ValueError("exposed label, multiple packets or changed scientific job")
            render = offline_render(tokenizer, request)
            if base and render != base["renders"][name]:
                raise ValueError(f"{name}: archived text or token vector changed")
            requests[label] = request
            renders[label] = {**render, "request_sha256": digest(request)}
    if (len(requests) != len(jobs) or len(jobs) != calls or sum(r["tokens"] for r in renders.values()) != tokens
            or digest([r["request_sha256"] for r in renders.values()]) != ordered):
        raise ValueError("unapproved order, prompt volume or request identity")
    return requests, renders


def population(batches, inventories):
    briefs, questions, requests, occurrences = {}, {}, set(), 0
    for block, (config, users, key, _) in batches.items():
        if config["suite"] == "premises":
            continue
        requests.update(r["request_sha256"] for r in inventories[block]["renders"].values())
        for case, user in users.items():
            occurrences += 1
            identity = digest(user)
            ref = key[case]
            question = digest(check_packet(user)["original_request"]["question"])
            questions.setdefault(question, set()).add(identity)
            result = {"expected": ref["expected"], "targets": required(ref)}
            if briefs.setdefault(identity, result) != result:
                raise ValueError("aliased briefs disagree on decision or targets")
    counts = Counter(r["expected"] for r in briefs.values())
    targets = Counter()
    for row in briefs.values():
        targets[row["expected"]] += len(row["targets"])
    if ((occurrences, len(briefs), len(questions), len(requests)) != (91, 89, 57, 283)
            or Counter(map(len, questions.values())) != {2: 32, 1: 25}
            or counts != {"accept": 57, "material_correction": 28, "citation_repair": 4}
            or targets["material_correction"] != 31 or targets["citation_repair"] != 8):
        raise ValueError("unexpected existing benchmark composition")
    return {"occurrences": occurrences, "distinct_briefs": len(briefs), "distinct_requests": len(requests),
            "questions": len(questions), "pairs": 32, "unpaired_positives": 25,
            "decisions": dict(counts), "target_counts": dict(targets)}


def construct(archive, folder, tokenizer, *, originals=None):
    """Regenerate independently on each host. Only live verification reads the original workstation bundles."""
    previous = read(archive / "reports-1214/baselines/1214-direct-0ea3de98.json")
    if digest(previous) != PREVIOUS or digest(reference(archive)) != NONREUSE:
        raise ValueError("historical inventory or nonreuse identities changed")
    folder.mkdir(mode=0o700)
    cases.build(folder / "cross-topic")
    matrix = cases.inspect(folder / "cross-topic")
    batches, inventories = {}, {}
    for block in BLOCKS:
        values = batches[block] = batch(archive, block, matrix, originals=originals)
        config, users, key, _ = values
        requests, renders = render_batch(block, values, tokenizer, previous["workloads"])
        directory = folder / block
        directory.mkdir()
        for name, value in (("messages", users), ("grading-key", key), ("requests", requests)):
            save(directory / f"{name}.json", value)
        inventories[block] = {"config": config, "order": list(requests), "renders": renders,
                              "prompt_tokens": sum(r["tokens"] for r in renders.values()),
                              "minimum_headroom": min(r["reserved_headroom"] for r in renders.values())}
    if (inventories["premises-437"]["order"] != inventories["premises-1437"]["order"]
            or sum(len(p["order"]) for p in inventories.values()) != LIMITS["primary"]
            or sum(p["prompt_tokens"] for p in inventories.values()) != 1071861):
        raise ValueError("campaign volume or matched order changed")
    manifest = {"protocol": PROTOCOL, "qualification_credit": 0, "implementation": implementation(),
                "model": MODEL, "shards": SHARDS, "prior_execution_identities": NONREUSE,
                "previous_render_inventory": PREVIOUS, "active_manifest": ACTIVE_SHA,
                "limits": LIMITS, "order": list(BLOCKS), "blocks": inventories,
                "population": population(batches, inventories), "files": index_files(folder)}
    save(folder / "manifest.json", manifest)
    return manifest, batches


def verify(archive, tokenizer, pin, *, originals=None):
    """Authenticate the complete freeze before any server is allowed to start."""
    folder = archive / "reports-1214" / INVENTORY
    with TemporaryDirectory(dir=archive) as scratch:
        rebuilt = Path(scratch) / "inventory"
        manifest, batches = construct(archive, rebuilt, tokenizer, originals=originals)
        if digest(manifest) != pin or index_files(folder) != index_files(rebuilt):
            raise ValueError("unmatched diagnostic freeze or campaign pin")
    return manifest, batches
