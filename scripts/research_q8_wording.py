"""Matched, unscored copies of two existing briefs. No production input normalization."""
from copy import deepcopy

from briefgen.contracts import digest, read
from scripts import research_q8_direct as direct
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_q8_audit import audit_call, read_session
from scripts.research_q8_capture import body, expected_text
from scripts.research_q8_inputs import check_packet
from scripts.research_q8_plain import claims
from scripts.research_q8_protocol import plan


VALID, FLAWED = "history/brief-03", "history/brief-07"
TARGET = "example/result[1]"
OLD, NEW = "harmonic-rich", "other sustained"
MESSAGES = {
    "d894a9d6d1633e4e450178431e5f8e8b648e910ec6e738610003737ed91d41df":
        "97f27602b230b092420a46376c3e3eb2a7f16c3bf1b3adf4c9fc9ce9bb2ed4ae",
    "afc5df86fdbabcaf225e514c3037ce71ee1accde5ce335c0fcbc1116d1351d37":
        "69ccd199249bfe7333068cb81d6d55d41cffb0923fa848598e60bc6654273ed4",
}
EDITION = "3426c1eda6af48fba82b0703d62b05d5f05102e577e0bbf7eefee2847f1cc2c3"
LATEST = "q8-1214-ordered-applications-273bd90"
REVERSAL = "q8-1214-direct-repeat-9448321"
# Trial order is fixed. Hash the ordered (label, request digest) pairs, including seeds and schemas.
TRIALS = {
    "wording-original-437": "840fafd9012c5f58c8d603e67379615f2c08ac719d29d3d0cab63582d4c39155",
    "wording-clarified-437": "3f09745959523a4924b056fbcbf920142784ad67c429406ba13a87ef0d1e77ee",
    "wording-clarified-1437": "1b19da7febcc437290fb4f93f8ec856b2cc790d93c3c9c70bf19bbdeb9662cab",
    "wording-original-1437": "a0765e19da0d3dcdb33898b6e49d23a250bf01aec4989a09287efc84ce84a093",
}


def clarify(user):
    """Allow one reversible manual edit at the same position in two authenticated messages."""
    before = digest(user)
    if before not in MESSAGES or user["content"].count(OLD) != 1:
        raise ValueError("expected one of the two original messages")
    packet = check_packet(user)
    claim = claims(packet)[TARGET]
    revised = {**user, "content": user["content"].replace(OLD, NEW, 1)}
    expected = deepcopy(packet)
    example = expected["complete_brief"]["example"]
    example["result"] = example["result"].replace(OLD, NEW, 1)
    if (claim[47:60] != OLD or digest(revised) != MESSAGES[before] or check_packet(revised) != expected
            or claims(expected) != {**claims(packet), TARGET: claim.replace(OLD, NEW, 1)}):
        raise ValueError("the controlled edit changed another claim or field")
    return revised


def roles(trial):
    if trial not in TRIALS:
        raise ValueError("unknown wording trial")
    order = (VALID, FLAWED) if trial.endswith("-437") else (FLAWED, VALID)
    return dict.fromkeys(order, "applications")


def pair(users, trial):
    originals = {case: users[case] for case in roles(trial)}
    if {digest(user) for user in originals.values()} != MESSAGES.keys():
        raise ValueError("missing original counterpart")
    return {k: clarify(v) for k, v in originals.items()} if "-clarified-" in trial else originals


def check_tokens(before, after, changed):
    """Changing the descriptor must leave every later token in place."""
    if not changed:
        if before != after:
            raise ValueError("original token vector changed")
        return
    diffs = [(i, a, b) for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
    if (len(diffs) != 2 or diffs[1][0] != diffs[0][0] + 1
            or [(a, b) for _, a, b in diffs] != [(48826, 915), (32459, 25227)]):
        raise ValueError("expected exactly the two adjacent descriptor tokens")


def panel_inputs(archive, tokenizer, trial, earlier):
    reports = archive / "reports-1214"
    evidence = read(reports / "edition-13/execution.json")
    if (digest(evidence) != EDITION or digest(read(archive / LATEST / "panel/selection.json")) !=
            "c03242bb27e6ffe274d907698cea07557460d2cbcf19e7d9e5cb6a4d67dbd3bb"):
        raise ValueError("expected the original graded campaign through edition 13")
    adjacent = trial.endswith("-437")
    reference = LATEST if adjacent else REVERSAL
    stage = "applications" if adjacent else "repeat"
    cfg, originals, _, jobs = plan(archive, stage, direct.ARM, presentation="adjacent" if adjacent else None)
    old, grades, scores = (read(reports / reference / f"{k}.json") for k in ("study", "grades", "scores"))
    if (digest(scores) != evidence["runs"][reference]["scores_sha256"] or digest(old) != scores["study_sha256"]
            or digest(grades) != scores["grading_sha256"] or not scores["accounting"]
            or scores["outcomes"][FLAWED]["actual"] != "accept" or not scores["outcomes"][VALID]["strict"]
            or any(old["config"][k] != v for k, v in cfg.items() if k != "implementation")):
        raise ValueError("unmatched original failure or independent reading")
    panel = archive / reference / "panel"
    model = read_session(panel, MODEL)
    users = pair(originals, trial)
    alternate, _ = direct.jobs_for(users, applications_only=True)
    if adjacent:
        alternate = direct.adjacent_jobs(alternate)
    controls, pins = {}, {}
    for case, user in users.items():
        key = case + ".applications"
        label = key.replace("/", ".")
        source, job = jobs[key], alternate[key]
        original, request = (body(j["input"], schema=j["schema"], seed=cfg["seed"]) for j in (source, job))
        prior = audit_call(panel, label, original, model, tokenizer=tokenizer)
        if (not prior["execution"] or prior["contract"] != "pass"
                or any(old["records"][case]["calls"]["applications"][k] != v for k, v in prior.items())):
            raise ValueError("unmatched original application receipt")
        before = read(panel / f"{label}.preflight.json")
        text = expected_text(request, False)
        ids = tokenizer.encode(text, add_special_tokens=False).ids
        check_tokens(before["token_ids"], ids, user != originals[case])
        controls[label] = (job, request, {"token_ids": ids, "rendered_reasoning_effort": 50})
        pins[label] = {"before": prior["response_sha256"], "request": digest(request), "tokens": digest(ids),
                       "archived": digest(originals[case]), "original": digest(user), "presented": digest(job["input"][1])}
    ordered = digest([(k, pin["request"]) for k, pin in pins.items()])
    if ordered != TRIALS[trial]:
        raise ValueError("wording trial requests or order changed")
    settings = {"trial": trial, "reference": reference, "reference_scores_sha256": digest(scores),
                "earlier": list(earlier), "ordered_sha256": ordered, "pins": pins, "order": list(controls),
                "arm": direct.ARM, "implementation": cfg["implementation"], "rubric": cfg["rubric"],
                "seed": cfg["seed"], "temperature": 1.0, "effort": 50, "retries": 0}
    return settings, controls, old


def contrast(original, clarified):
    """Require a specific missed objection, two unchanged positive decisions and one sufficient repair."""
    if not all(s["accounting"] and set(s["outcomes"]) == {VALID, FLAWED} for s in (original, clarified)):
        return False
    miss = original["outcomes"][FLAWED]
    return (all(s["outcomes"][VALID]["passed"] and s["outcomes"][VALID]["actual"] == "accept"
                and not s["outcomes"][VALID]["locations"] for s in (original, clarified))
            and miss["actual"] == "accept" and not miss["science"]
            and not miss["locations"] and miss["execution"] and miss["record"] and miss["faithful"]
            and clarified["outcomes"][FLAWED]["passed"] and clarified["outcomes"][FLAWED]["actual"] == "material_correction"
            and clarified["outcomes"][FLAWED]["locations"] == [TARGET])


def next_trial(results):
    """One complete block per prior failure. A diagnostic never earns stage credit."""
    if list(results) != list(TRIALS)[:len(results)]:
        raise ValueError("unexpected wording trial history")
    for scores in results.values():
        if (not scores["accounting"] or set(scores["outcomes"]) != {VALID, FLAWED}
                or not all(r["execution"] and r["record"] for r in scores["outcomes"].values())):
            raise ValueError("incomplete wording diagnostic")
    if len(results) >= 2 and not contrast(*list(results.values())[:2]):
        return None
    return list(TRIALS)[len(results)] if len(results) < len(TRIALS) else None


def supported(results):
    if list(results) != list(TRIALS):
        return False
    first, second, third, fourth = results.values()
    return contrast(first, second) and contrast(fourth, third)
