"""Publish a read-only edition of individual and consolidated local research results."""
import argparse
from html import escape
import json
from pathlib import Path
import re

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts import research_q8_comparison as ab, research_q8_plain_audit as plain, research_q8_wording as wording
from scripts.research_q8_direct import ARM as DIRECT
from scripts.research_q8_inputs import check_packet, cohort
from scripts.research_q8_installation import installation
from scripts.research_q8_metrics import summarize
from scripts.research_q8_plain import mentioned
from scripts.research_q8_protocol import DIRECT_STAGES, STAGES
from scripts.research_q8_qualification import score
from scripts.research_q8_scoring import submitted_drafts
from scripts.research_q8_selection import metadata
from scripts.research_q8_targeted import score as score_targeted
from scripts.research_q8_telemetry import server_tasks, startup


STAGE_NAME = {"applications": "Four application reviews", "first": "Four complete reviews", "repeat": "Four in reverse order",
              "twenty": "Matched 20", "development": "Original 40", "historical": "Historical 35",
              "core": "Independent historical core"}
TRIAL = {"materiality": "Claim-level materiality", "adjacent": "Scenario immediately before result",
         "control": "Fresh unchanged control",
         "wording-original-437": "Original wording · scenario first · 437",
         "wording-clarified-437": "Clarified copy · scenario first · 437",
         "wording-clarified-1437": "Clarified copy · original order · 1437",
         "wording-original-1437": "Original wording · original order · 1437"}


def cell(value):
    if value is None:
        return "—"
    if type(value) is bool:
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        return f"{value:,}"
    return escape(str(value), quote=False).replace("|", "&#124;").replace("\n", " ")


def table(header, rows):
    return "\n".join("| " + " | ".join(map(cell, row)) + " |" for row in
                     (header, ["---"] * len(header), *rows))


def seconds(value):
    return round(value, 3) if value is not None else None


def costs(groups):
    return table(("Scope", "Attempts", "Calls", "Verified", "Prompt", "Generated", "Reasoning",
                  "Call s", "VRAM MiB", "RSS GiB", "Swap GiB: process / host"),
                 [(name, m["attempts"], m["calls"], m["execution_verified"], m["prompt_tokens"],
                   m["generated_tokens"], m["reasoning_tokens"], m["call_seconds"], m["peak_vram_mib"],
                   m["peak_rss_gib"], f"{cell(m['peak_process_swap_gib'])} / {cell(m['peak_host_swap_gib'])}")
                  for name, m in groups.items()])


def load(folder, name):
    """Recompute published scores from the bound independent assessment. No promotion authority."""
    path = folder / name
    study = read(path / "study.json")
    if study["run"] != name:
        raise ValueError("unexpected run identity")
    key = "extraction-grades" if "phase" in study else "grades"
    grades = read(path / f"{key}.json")
    if "diagnostic" in study:
        scores = score_targeted(study, grades, *cohort(folder.parent, "four"))
    elif "config" in study:
        cfg = study["config"]
        direct = cfg.get("arm") == DIRECT
        suite, seed, reverse = (DIRECT_STAGES if direct else STAGES)[cfg["stage"]]
        users, refs = cohort(folder.parent, suite)
        if reverse:
            users = dict(reversed(users.items()))
        if (cfg["suite"], cfg["seed"]) != (suite, seed):
            raise ValueError("unexpected study settings")
        scores = score(study, users, refs, grades)
    elif "phase" in study:
        scores = plain.evaluate(study, grades)
    else:
        scores = ab.evaluate(study, grades)
    if canonical(scores) != canonical(read(path / "scores.json")):
        raise ValueError(f"{name}: published grades do not reproduce the reported scores")
    return study, grades, scores


def application_drafts(study, scores):
    """Count independently sufficient drafts even when a different part of the review failed."""
    proposals = []
    sufficient = dict.fromkeys(scores["summary"], 0)
    for label in study["order"]:
        row = study["reviews"][label]
        grade = scores["records"][label]["grade"]
        drafts = submitted_drafts({"roles": ["applications"], "calls": {"applications": row},
                                   "result": {"initial": {"tasks": {"applications": row["task"]}}}})
        target = ab.TARGETS.get(row["case"])
        if target and grade["repair"] == "sufficient" and any(d["location"] == target for d in drafts):
            sufficient[row["arm"]] += 1
        for draft in drafts:
            proposals.append((label, draft["location"], grade["repair"], row["task"]["verified"],
                              scores["records"][label]["scores"]["strict"], draft["text"]))
    return sufficient, proposals


def applications(study, scores, previous, drafts=None):
    rows = scores["records"]
    totals = scores["summary"]
    result = "; ".join(f"{arm} {v['strict']}/4 strict, "
                       f"{drafts[0][arm] if drafts else v['sufficient']}/2 sufficient drafts"
                       for arm, v in totals.items())
    note = ("Archived 1017 controls, selected from two earlier 20-case runs. Excluded from new campaign totals."
            if study["run"] == "archives" else
            "Matched AB, BA, AB, BA order. Each arm reviews the same four applications at seed 437.")
    text = [note, "A uses delimiters and a deterministic parser. B uses integrated JSON Schema. "
            "These are application judgments only.",
            table(("Arm", "Executions", "Verified records", "Correct science", "Grounded", "Exact targets",
                   "False accepts", "Strict corrections" if drafts else "Sufficient drafts", "Strict"),
                  [(arm, *(s[k] for k in ("execution", "verified", "science", "grounded", "target_match",
                                          "false_accepts", "sufficient", "strict"))) for arm, s in totals.items()]),
            table(("Arm", "Case", "Judgment", "Parsed", "Science", "Draft", "Strict", "Independent assessment"),
                  [(r["arm"], r["case"], r["grade"]["judgment"], r["scores"]["parsed"], r["grade"]["science"],
                    r["grade"]["repair"], r["scores"]["strict"], r["grade"]["basis"])
                    for r in (rows[k] for k in study["order"])])]
    if drafts:
        text.extend(["## Correction drafts",
                     "The draft count covers the two defective cases per arm. A strict correction also requires a "
                     "verified record, a grounded judgment and the exact target. An excluded proposal earns no "
                     "credit toward qualification.",
                     table(("Review", "Target", "Draft grade", "Record verified", "Strict", "Submitted text"),
                           drafts[1])])
        errors = [(label, rows[label]["protocol_error"]) for label in study["order"] if rows[label]["protocol_error"]]
        if errors:
            text.append(table(("Review", "Record validation error"), errors))
    delta = {}
    if previous:
        delta = ab.compare(study, scores, previous[0], previous[2])
        text.extend([f"## Change from `{delta['from']}`",
                     "Every pair has a matching request, prompt and independently tokenized input. "
                     "A changed answer on a single pair cannot establish the cause.",
                     table(("Review", "Judgment before → after", "Strict before → after", "Science regressed",
                            "Same final", "Same reasoning", "Δ call s"),
                           [(label, " → ".join(d["judgments"]), " → ".join(map(cell, d["strict"])),
                             d["scientific_regression"], d["same_final"], d["same_reasoning"],
                             round(d["seconds_delta"], 3)) for label, d in delta["differences"].items()])])
    return result, text, delta


def transcription(study, scores):
    rows = scores["extractions"]
    correct = f"{scores['science_correct']}/{scores['science_calls']} correct scientific reviews"
    faithful = f"{sum(r['faithful'] for r in rows.values())}/{len(rows)} faithful extractions"
    result = f"{correct}; {faithful}; screen {'passed' if scores['screen_passed'] else 'failed'}"
    text = ["The scientific grades were sealed before extraction. The extractor saw the completed answers "
            "with passage identifiers. Independent fidelity grades compare those answers with the resulting index.",
            table(("Scientific review", "Science", "Grounded", "Draft", "Missing checks", "Independent basis"),
                  [(label, g["science"], ab.grounded(g), g["repair"], "; ".join(study["proof_gaps"][label]) or None,
                    g["basis"])
                   for label, g in study["science"].items()]),
            table(("Extraction", "Executed", "Faithful", "Inventory agrees", "Validated", "Exact targets",
                   "Decision", "Independent basis", "Failure"),
                  [(label, r["execution"], r["faithful"], r["transcribed"] and not r["inventory_difference"],
                    r["validated"], r["mapped"], r["decision"], r["basis"], r["failure"])
                   for label, r in rows.items()])]
    if study.get("prior"):
        text.append(f"Previously graded applications: `{study['prior']}`. Only new calls enter this run's costs.")
        text.append(table(("Case", "Decision and proposals stable under reversal"), scores["order_stable"].items()))
    return result, text, {}


def reference_links(packet, passages, observations):
    """Measure what the raw passage links recover, independent of the assigned judgment or validity."""
    links = set()
    for item in observations or ():
        refs = item["passages"]
        if len(refs) == len(set(refs)) and set(refs) <= passages.keys():
            links.update(refs)
    identifiers = {"claims": packet["citation_map"].keys(),
                   "evidence": {r["id"] for r in packet["retained_excerpts"]} | packet["checked_calculations"].keys()}
    result = {"passages": {"original": sorted(passages), "linked": sorted(links) if observations is not None else None}}
    for field, ids in identifiers.items():
        where = {key: {ref for ref, text in passages.items() if mentioned(key, text)} for key in ids}
        result[field] = {"original": sorted(k for k, refs in where.items() if refs),
                         "linked": sorted(k for k, refs in where.items() if refs & links)
                         if observations is not None else None}
    return result


def extraction_references(archive, study):
    """Include partial coverage of rejected indexes without rescuing any failed extraction."""
    users, _ = cohort(archive, "four")
    run = study["run"]
    rows, links, drafts = [], {}, []
    grades = {**study["previous_science"], **study["science"]}
    for label, result in study["extractions"].items():
        case = label.rsplit(".", 1)[0]
        packet = check_packet(users[case.replace(".", "/", 1)])
        audit = study["audits"].get(label, {})
        observations = None
        if audit.get("execution") and audit["contract"] == "pass":
            raw = archive / run / "panel" / f"{label}.response.json"
            if sha(raw) != audit["response_sha256"]:
                raise ValueError(f"{label}: extraction response changed after grading")
            answer = read(raw)["choices"][0]["message"]["content"]
            observations = json.loads(answer)["observations"]
        links[label] = {}
        # A failed role can prevent a combined request. Other roles may still have proposed edits.
        roles = result.get("roles") or [k.rsplit(".", 1)[1] for k in grades if k.rsplit(".", 1)[0] == case]
        for role in roles:
            key = f"{case}.{role}"
            passages = study["records"][key]["passages"]
            coverage = reference_links(packet, passages, observations)
            links[label][role] = coverage
            counts = [f"{len(v['linked'])}/{len(v['original'])}" if v["linked"] is not None else None
                      for v in coverage.values()]
            rows.append((label, role, *counts))
            if not label.endswith(".reverse"):
                grade = grades[key]
                for finding in grade["observations"]:
                    for text in finding.get("replacements", ()):
                        drafts.append((key, finding.get("location"), grade["repair"], text))
    evidence = (f"[Sealed answers](../../{run}/panel/science.json) · "
                f"[Independent inventory](../../{run}/panel/science-grades.json) · "
                f"[Extraction records](../../{run}/panel/extractions.json)")
    if study.get("prior"):
        evidence += f" · [Prior applications]({study['prior']}.md)"
    sections = ["## Passage and reference coverage", evidence,
                "Linked / original, counted once per reviewer and identifier. A link must belong to one role. "
                "These counts include usable links in rejected indexes. They measure access to the original text; "
                "the independent assessment checks whether the index preserves the meaning and attribution.",
                table(("Extraction", "Role", "Passages", "Claim IDs", "Evidence IDs"), rows)]
    if drafts:
        sections.extend(["## Original scientific proposals",
                         table(("Review", "Location", "Draft grade", "Submitted text"), drafts)])
    return links, sections


def application_comparison(crossover, applications):
    """Intersect the existing review checks by case. Costs include C's separate indexes, never its extension."""
    study, _, scores = crossover
    initial, _, assessed = applications
    checks = {"A": {}, "B": {}, "C": {}}
    for row in scores["records"].values():
        flags = row["scores"]
        checks[row["arm"]][row["case"]] = {
            "execution": row["execution"], "science": flags["science"], "record": flags["verified"],
            "grounding": flags["grounded"], "targets": flags["target_match"],
        }
    if initial["phase"] != "applications":
        raise ValueError("compare only the four application reviews")
    for label, row in assessed["extractions"].items():
        review = label.removesuffix(".extract") + ".applications"
        grade = initial["science"][review]
        checks["C"][row["case"]] = {
            "execution": initial["audits"][review]["execution"] and row["execution"],
            "science": grade["science"] == "correct", "record": row["validated"],
            "grounding": ab.grounded(grade), "targets": row["mapped"], "fidelity": row["faithful"],
            "inventory": row["transcribed"] and not row["inventory_difference"],
        }
    drafts, _ = application_drafts(study, scores)
    drafts["C"] = sum(plain.sufficient_draft(initial["science"][case.replace("/", ".") + ".applications"])
                      for case in ab.TARGETS)
    costs = {**study["costs"], "C": initial["measurements"]["summary"]}
    summary, rows = {}, []
    for arm, cases in checks.items():
        if set(cases) != set(ab.CASES):
            raise ValueError("unmatched application panel")
        passed = sum(all(flags.values()) for flags in cases.values())
        cost = costs[arm]
        summary[arm] = {"run": (initial if arm == "C" else study)["run"], "cases": cases,
                        "passed_review": passed, "sufficient_raw_proposals": drafts[arm], "costs": cost}
        rows.append((arm, passed, drafts[arm], cost["calls"], cost["reasoning_tokens"], cost["call_seconds"]))
    failures = [(case, *(", ".join(k for k, passed in checks[arm][case].items() if not passed) or "pass"
                         for arm in checks)) for case in ab.CASES]
    return summary, [
        "## 1214 application comparison",
        "Each reviewer saw the same four briefs. Review requires execution, correct science, a verified record, "
        "grounding and exact targets on the same case. C also requires faithful extraction and agreement with "
        "the sealed inventory. The table counts sufficient drafts independently on the two defective briefs. "
        "C costs include its application extractions. A combined review and order checks are additional requirements for C.",
        table(("Reviewer", "Review / 4", "Drafts / 2", "Calls", "Reasoning tokens", "Call s"), rows),
        "Missing review checks by case. A pass here covers the application review only.",
        table(("Brief", "A · delimiter", "B · integrated JSON", "C · separate extraction"), failures),
    ]


def complete(study, grades, scores, earlier):
    cfg, summary = study["config"], scores["summary"]
    result = f"{summary['strict']}/{summary['cases']} strict; {'passed' if scores['clean'] else 'blocked'}"
    rows = scores["outcomes"]
    policy = "all verified material targets" if cfg["write_single"] else "targets with multiple drafts or no draft"
    middle, fields = ("Grounded", "Adjudication"), ("grounded", "adjudication")
    if cfg["arm"] == DIRECT:
        policy = "all verified material targets" if cfg["write_single"] else "targets with distinct competing drafts"
        middle = ("Operative support", "Educational", "Faithful", "Unnecessary")
        fields = ("grounded", "educational", "faithful", "unnecessary")
    text = [f"Reviewer {cfg['arm']}, seed {cfg['seed']}. JSON writer for {policy}. "
            "Every primary role, proposal, decision and final edit is graded on its own evidence.",
            f"Correct science on {summary['science']} briefs. {summary['matched']} matching dispositions, "
            f"{summary['targets']} exact target sets, {summary['false_accepts']} false acceptances. "
            f"Strict results: {summary['valid_accepted']} valid, {summary['sufficient_material']} material, "
            f"{summary['sufficient_citation']} citation-only. Complete accounting: {cell(scores['accounting'])}.",
            table(("Case", "Expected", "Actual", "Complete", "Science", *middle,
                   "Targets", "Action sufficient", "Strict", "Basis"),
                  [(case, *(r[k] for k in ("expected", "actual", "complete", "science", *fields,
                                           "targets", "repair_ok", "strict", "basis")))
                   for case, r in ((c, rows[c]) for c in cfg["case_order"])])]
    if cfg["arm"] == DIRECT:
        if cfg.get("presentation") == "adjacent":
            text.insert(1, "Primary reviews see the example scenario immediately before its result. "
                        "All other fields, instructions, schemas and writer inputs retain their original order. "
                        "The study records separate hashes for the original and presented packets.")
        text.append("The direct protocol grades the evidence needed for the decision and teaching text. "
                    "Incidental inaccuracies are recorded separately. Earlier A/B/C scores use the original rubric.")
        notes = [(case, error) for case, g in grades["reviews"].items() for error in g["auxiliary_errors"]]
        if notes:
            text.append(table(("Case", "Auxiliary error and independent justification"), notes))
    edits, retained, unused, rereviews, fidelity, failures = [], [], [], [], [], []
    for case, row in rows.items():
        if "disagreement" in row:
            d = row["disagreement"]
            text.append(f"**Historical topic 15.** The frozen decision is accept. The reviewer returned "
                        f"{d['actual']}. The unbound excerpt `{d['source']}` completes the sentence with "
                        f"“{d['continuation']}” at `{d['location']}`. Detected: {cell(d['detected'])}.")
        if "rereview" in row or (cfg["citation_rereview"] and row["expected"] == "citation_repair"):
            revised = row.get("rereview", {})
            rereviews.append((case, row["citation_copy"], revised.get("actual"), revised.get("strict"),
                              revised.get("basis")))
        for key, value in [(case, row), ("citation-" + case, row.get("rereview", {}))]:
            if not value:
                continue
            record = study["records"][key]
            for draft in value["unused_drafts"]:
                unused.append((key, draft["role"], draft["location"], draft["quality"], draft["text"], draft["basis"]))
            if not value["strict"]:
                for role, review in grades["reviews"][key]["roles"].items():
                    task = record["result"].get("initial", {}).get("tasks", {}).get(role, {})
                    if review["science"] != "correct" or not task.get("verified"):
                        failures.append((key, role, review["science"], review["basis"], task.get("protocol_error")))
            if value.get("extraction"):
                extraction = value["extraction"]
                fidelity.append((key, extraction["faithful"], extraction["complete"],
                                 grades["reviews"][key]["extraction"]["basis"]))
            for loc, grade in value.get("edits", {}).items():
                edit = record["result"]["edits"][loc]
                options = record["result"]["targets"][loc]["replacement_options"]
                for item, quality in zip(options, grade["drafts"], strict=True):
                    retained.append((key, ", ".join(item["roles"]), loc, quality, item["text"]))
                final = edit.get("replacement") or edit.get("withhold") or edit.get("error")
                edits.append((key, loc, grade["method"], ", ".join(grade["drafts"]) or None, grade["quality"],
                              final or ", ".join(edit["binding_additions"]), grade["basis"]))
    for title, header, details in (
            ("Failed roles", ("Case", "Role", "Science", "Independent basis", "Record error"), failures),
            ("Proposals considered for edits", ("Case", "Roles", "Location", "Grade", "Text"), retained),
            ("Corrections", ("Case", "Target", "Method", "Drafts", "Final", "Text or source", "Basis"), edits),
            ("Proposals excluded from final edits", ("Case", "Role", "Location", "Grade", "Text", "Basis"), unused),
            ("Fresh citation review", ("Case", "Exact copy", "Decision", "Strict", "Basis"), rereviews),
            ("Extraction fidelity", ("Case", "Faithful", "Complete", "Basis"), fidelity)):
        if details:
            text.extend(["## " + title, table(header, details)])
    delta = {}
    for label, item in study["repeats"].items():
        old_study, old_grades, _ = earlier[item["prior_run"]]
        old, role = item["prior_case"], item["role"]
        if "config" in old_study:
            before = old_grades["reviews"][old]["roles"][role]
        elif "phase" in old_study:
            before = old_study["science"][old.replace("/", ".") + "." + role]
        else:
            before = old_grades["reviews"][cfg["arm"] + "." + old.replace("/", ".") + "." + role]
        after = grades["reviews"][item["case"]]["roles"][role]
        delta[label] = {**item, "science": [before["science"], after["science"]],
                        "scientific_regression": before["science"] == "correct" and after["science"] != "correct"}
    if delta:
        text.extend(["## Repeated primary reviews", table(
            ("Review", "Earlier case", "Same request", "Same final", "Same reasoning", "Science before → after"),
            [(label, d["prior_case"], d["same_request"], d["same_final"], d["same_reasoning"],
              " → ".join(d["science"])) for label, d in delta.items()])])
    return result, text, delta


def decoding(study):
    """Show how much of each generated token count is accounted for without exposing private text."""
    if "sessions" in study:
        calls = {label: row["audit"] for label, row in study["reviews"].items()}
    elif "phase" in study:
        calls = study["audits"]
    else:
        calls = {case.replace("/", ".") + "." + tag: call for case, row in study["records"].items()
                 for tag, call in row["calls"].items()}
    return {k: calls[k]["completion_counts"] for k in study["order"] if "completion_counts" in calls[k]}


def targeted(study, grades, scores, earlier):
    cfg = study["diagnostic"]
    prior, before, previous = earlier[cfg["reference"]]
    if digest(previous) != cfg["reference_scores_sha256"]:
        raise ValueError("targeted diagnostic reference changed")
    rows, drafts, delta = [], [], {}
    for label in study["order"]:
        case, role = label.replace(".", "/", 1).rsplit(".", 1)
        old = prior["records"][case]["calls"][role]
        new = study["records"][case]["calls"][role]
        pins = cfg["pins"][label]
        if (old["response_sha256"] != pins["before"] or new["request_sha256"] != pins["request"]
                or (new["execution"] and new["token_ids_sha256"] != pins["tokens"])):
            raise ValueError("targeted input or original response changed")
        grade, outcome = grades["reviews"][case], scores["outcomes"][case]
        science = [before["reviews"][case]["roles"][role]["science"], grade["science"]]
        delta[label] = {"science": science, "scientific_regression": science[0] == "correct" and science[1] != "correct",
                        "responses": [old["response_sha256"], new["response_sha256"]]}
        rows.append((label, " → ".join(science), outcome["record"], outcome["grounded"], outcome["faithful"],
                     outcome["educational"], outcome["targets"], outcome["passed"], grade["basis"]))
        drafts.extend((label, d["location"], d["quality"], d["text"], d["basis"]) for d in outcome["drafts"])
    result = f"{scores['passed']}/{len(rows)} targeted roles passed; diagnostic only"
    paired = cfg.get("trial") in wording.TRIALS
    note = ("The same two full application packets are used within each comparison. "
            "Only the clarified copies replace “harmonic-rich” with “other sustained” at `example/result[1]`."
            if paired else "Each call uses the full original packet and role.")
    text = [f"Reference `{cfg['reference']}`. Native effort {cfg['effort']}, temperature {cfg['temperature']}, "
            f"seed {cfg['seed']}. {note} No writer or qualification credit. "
            f"Complete accounting: {cell(scores['accounting'])}.",
            table(("Role", "Science before → after", "Verified", "Supported", "Faithful", "Educational", "Targets",
                   "Passed", "Independent assessment"), rows)]
    if drafts:
        text.extend(["## Submitted proposals", table(("Role", "Target", "Grade", "Text", "Basis"), drafts)])
    if paired:
        results = {}
        for ref in cfg["earlier"]:
            prev, _, points = earlier[ref["run"]]
            if digest(points) != ref["scores_sha256"] or prev["diagnostic"]["trial"] != ref["trial"]:
                raise ValueError("changed wording comparison")
            results[ref["trial"]] = points
        if wording.next_trial(results) != cfg["trial"]:
            raise ValueError("unexpected wording trial")
        results[cfg["trial"]] = scores
        text.extend(["## Original and clarified wording",
                     "Compare the wording within each seed. The two blocks have different presentations and case orders.",
                     table(("Trial", "Valid decision", "Flawed decision", "Flawed targets", "Passed"),
                           [(TRIAL[k], s["outcomes"][wording.VALID]["actual"],
                             s["outcomes"][wording.FLAWED]["actual"],
                             ", ".join(t or "withhold" for t in s["outcomes"][wording.FLAWED]["locations"]) or None,
                             f"{s['passed']}/2") for k, s in results.items()])])
        if len(results) in {2, 4}:
            match = wording.contrast(*results.values()) if len(results) == 2 else wording.supported(results)
            text.append("Prespecified contrast reproduced through this block: " + cell(match) + ".")
    elif "trial" in cfg:
        comparisons = {"Original reversal": prior}
        for ref in cfg["earlier"]:
            prev, _, points = earlier[ref["run"]]
            if (ref["scores_sha256"] != digest(points) or prev["order"] != study["order"]
                    or prev["diagnostic"]["trial"] != ref["trial"]):
                raise ValueError("changed four-role comparison")
            comparisons[TRIAL[ref["trial"]]] = prev
        comparisons[TRIAL[cfg["trial"]]] = study
        locations = []
        for label in study["order"]:
            case, role = label.replace(".", "/", 1).rsplit(".", 1)
            row = [label]
            for run in comparisons.values():
                task = run["records"][case]["result"]["initial"]["tasks"][role]
                row.append(", ".join(f.get("location", "withhold") for f in task["findings"])
                           or ("none" if task["verified"] else "incomplete"))
            locations.append(row)
        text.extend(["## Matched comparisons",
                     "Each row uses the same four responsibilities. The original reversal included other calls. "
                     "Every new session used seed 1437, effort 50 and temperature 1.0. "
                     "Materiality changes one instruction. Ordering restores the original instruction and swaps "
                     "only the adjacent scenario and result. A fresh control uses the original requests.",
                     costs({label: summarize([run["measurements"]["requests"][k] for k in study["order"]])
                            for label, run in comparisons.items()}),
                     table(("Role", *comparisons), locations)])
        auxiliary = [(case, note) for case, grade in grades["reviews"].items() for note in grade["auxiliary_errors"]]
        if auxiliary:
            text.extend(["## Auxiliary inaccuracies", table(("Case", "Assessment"), auxiliary)])
    if "prior_intervention" in cfg:
        name = cfg["prior_intervention"]
        trial, _, result_before = earlier[name]
        if (digest(result_before) != cfg["prior_scores_sha256"] or trial["order"] != study["order"]
                or trial["diagnostic"]["reference_scores_sha256"] != cfg["reference_scores_sha256"]):
            raise ValueError("prior intervention differs from the recorded comparison")
        text.extend(["## Separate interventions against the same control",
                     f"[Effort 75]({name}.md) kept temperature 1.0. The temperature test restored effort 50. "
                     "Each column counts only these three roles from its own session.",
                     costs({label: summarize([run["measurements"]["requests"][k] for k in study["order"]])
                            for label, run in (("Original", prior), ("Effort 75", trial), ("Temperature 0.7", study))})])
    return result, text, delta


def report(name, loaded, earlier, archive):
    study, grades, scores = loaded
    legacy = name == "archives"
    if "sessions" in study:
        prior = None if legacy else earlier["archives" if name == ab.POSTBOOT else ab.POSTBOOT]
        drafts = application_drafts(study, scores) if name.startswith("q8-1214-") else None
        result, text, delta = applications(study, scores, prior, drafts)
        title = ("1017 archive" if legacy else "1017 after maintenance" if name == ab.POSTBOOT else "1214") + " · A/B"
        metrics = {} if legacy else study["sessions"][name]
        requests = {k: study["reviews"][k]["measurement"] for k in study["order"]}
        groups = study["costs"]
        grades_summary = {k: {field: count for field, count in v.items() if field != "costs"}
                          for k, v in scores["summary"].items()}
        if drafts:
            for arm, count in drafts[0].items():
                grades_summary[arm]["sufficient_raw_proposals"] = count
    else:
        metrics, requests = study["measurements"], study["measurements"]["requests"]
        groups = metrics["stages"]
        if "diagnostic" in study:
            title = "1214 · Targeted primary reviews"
            if "prior_intervention" in study["diagnostic"]:
                title += " · temperature 0.7"
            if "trial" in study["diagnostic"]:
                title += " · " + TRIAL[study["diagnostic"]["trial"]]
            result, text, delta = targeted(study, grades, scores, earlier)
            grades_summary = {k: scores[k] for k in ("passed", "accounting")}
        elif "phase" in study:
            title = "1214 · C · " + study["phase"]
            result, text, delta = transcription(study, scores)
            links, sections = extraction_references(archive, study)
            text.extend(sections)
            grades_summary = {k: scores[k] for k in ("science_correct", "science_calls", "grounded", "sufficient_raw_proposals",
                                                       "order_stable", "execution", "screen_passed")}
            grades_summary["reference_links"] = links
            grades_summary.update({k: sum(r[k] for r in scores["extractions"].values())
                                   for k in ("faithful", "validated", "mapped", "transcribed")})
        else:
            title = "1214 · " + STAGE_NAME[study["config"]["stage"]]
            if study["config"].get("presentation") == "adjacent":
                title += " · " + TRIAL["adjacent"]
            if "temperature" in study["config"]:
                title += f" · temperature {study['config']['temperature']}"
            result, text, delta = complete(study, grades, scores, earlier)
            grades_summary = {**scores["summary"], "accounting": scores["accounting"], "clean": scores["clean"]}
    overall = summarize(list(requests.values()))
    if not legacy and (overall != metrics["summary"] or metrics["api_usd"] != 0):
        raise ValueError("costs differ from the local execution record")
    grade_file = "extraction-grades" if "phase" in study else "grades"
    lines = [f"# {title}", f"**{result}.**", f"`{name}` · [Study](../{name}/study.json) · "
             f"[Independent grades](../{name}/{grade_file}.json) · [Scores](../{name}/scores.json)",
             *text, "## Execution costs", costs({**groups, "Total": overall}),
             "Memory figures in the table are peaks sampled during calls. Times and reported token counts include "
             "failed attempts. A dash marks unavailable or inapplicable data."]
    if not legacy:
        mem = metrics["server_memory"]
        lines.append(f"Server startup {cell(seconds(metrics['load_seconds']))} s. "
                     f"Session including waits {cell(metrics['elapsed_seconds_including_waits'])} s. "
                     f"Peak device memory {cell(mem['peak_vram_mib'])} MiB, process RSS "
                     f"{cell(mem['peak_rss_gib'])} GiB, process / host swap {cell(mem['peak_process_swap_gib'])} / "
                     f"{cell(mem['peak_host_swap_gib'])} GiB. Minimum available RAM "
                     f"{cell(mem['min_host_available_gib'])} GiB. API spend $0.")
    lines.extend(["### Individual calls", table(
        ("Call", "Status", "Verified", "Reasoning state", "Reasoning tokens", "Seconds", "Headroom"),
        [(label, r["status"], r["execution_verified"], r["reasoning_state"], r["reasoning_tokens"],
          seconds(r["wall_seconds"]), r["reserved_headroom"])
         for label, r in ((k, requests[k]) for k in study["order"])])])
    changes = delta.get("differences", delta)
    counts = decoding(study)
    if counts:
        lines.extend(["### Completion token check",
                      "The independent tokenizer counts the returned final and reasoning separately. "
                      "Framing allows for the end token, a closing thought marker when thinking is enabled, "
                      "and the usual JSON fences for schema output. The difference is reported minus reconstructed. "
                      "A mismatch needs inspection: spacing and token boundaries can change on re-encoding.",
                      table(("Call", "Thinking requested", "Final", "Reasoning", "Framing", "Reported", "Difference"),
                            [(k, v["thinking"], v["final"], v["reasoning"], v["framing"], v["reported"],
                              v["difference"]) for k, v in counts.items()])])
    summary = {"title": title, "result": result, "grades": grades_summary, "costs": overall, "comparison": delta,
               "scientific_regressions": [k for k, d in changes.items() if d["scientific_regression"]],
               "study_sha256": digest(study), "scores_sha256": digest(scores), "archived": legacy,
               "session": {k: metrics.get(k) for k in (
                    "revision", "load_seconds", "elapsed_seconds_including_waits", "server_memory", "api_usd")}}
    if counts:
        summary["completion_check"] = {"checked": len(counts), "thinking_disabled": sum(
            not v["thinking"] for v in counts.values()), "differences": {k: v["difference"] for k, v in counts.items()
                                                                       if v["difference"]}}
    if name.startswith("q8-1214-"):
        pin = metrics.get("session_sha256", {}).get("model.log")
        if pin:
            log = server_tasks(archive / name / "panel/model.log", requests, pin)
            summary["server_tasks"] = log
            lines.extend(["### Server log", f"{log['launches']} launches, {log['released']} releases, "
                          f"{log['truncated']} context truncations. The server recorded "
                          f"{cell(log['timed_eval_seconds'])} s of prompt processing and generation. "
                          "These times are included in the call durations. Reasoning limits are checked separately.",
                          "Check: " + cell("; ".join(log["issues"])) if log["issues"] else
                          "All launches, token counts and timings match the client records."])
        else:
            lines.append("Server log unavailable for cross-checking.")
        observed = startup(archive, name)
        if observed:
            summary["startup"] = observed
            mem = observed["memory"]
            lines.extend(["### Startup samples",
                          f"[Observer](../baselines/startup-{name}/observer.json) · "
                          f"{mem['host_samples']} host and {mem['gpu_samples']} GPU readings over "
                          f"{observed['observation_seconds']} s through the initial server checks. "
                          f"Reached readiness: {cell(observed['ready'])}. Peak VRAM {cell(mem['peak_vram_mib'])} MiB, "
                          f"process RSS {cell(mem['peak_rss_gib'])} GiB, process / host swap "
                          f"{cell(mem['peak_process_swap_gib'])} / {cell(mem['peak_host_swap_gib'])} GiB. "
                          f"Minimum available RAM {cell(mem['min_host_available_gib'])} GiB. "
                          f"Host out-of-memory kills during observation: {cell(mem['oom_kill'])}."])
            if observed["failure"]:
                lines.append("Observer stopped early: " + cell(observed["failure"]))
    return summary, "\n\n".join(lines), list(requests.values())


def publish(archive, names, out):
    root = archive / "reports-1214"
    if (out.parent.resolve() != root.resolve() or out.exists() or names[:1] != ["archives"]
            or len(set(names)) != len(names) or any(v != ab.POSTBOOT and not re.fullmatch(
                r"q8-(?:install-)?1214-[a-z0-9-]+", v) for v in names[1:])):
        raise ValueError("use a fresh edition under reports-1214 and list each study once, starting with archives")
    loaded, summaries, reports, calls = {}, {}, {}, []
    for name in names:
        if name.startswith("q8-install-1214-"):
            data = installation(archive / name, directory=metadata(archive, name))
            result = f"{len(data['shards'])} verified files, {data['bytes']:,} bytes"
            summaries[name] = {"title": "1214 installation", "result": result, "installation": data}
            reports[name] = (f"# 1214 installation\n\n{result}. Duration {data['elapsed_seconds']:,} s; "
                             f"{data['disk_free_after']:,} bytes free. {len(data['interruptions'])} interruptions. "
                             "API spend $0.\n\n" + table(("File", "Bytes", "SHA-256", "Seconds"),
                              [(Path(r["path"]).name, r["size"], r["lfs"]["oid"], r["elapsed_seconds"])
                               for r in data["shards"]]))
            continue
        study = load(root, name)
        summary, page, measurements = report(name, study, loaded, archive)
        loaded[name] = study
        summaries[name], reports[name] = summary, page
        if not summary["archived"]:
            calls.extend(measurements)
    hashes = [m["artifacts"][".response.json"] for m in calls if ".response.json" in m["artifacts"]]
    if len(set(hashes)) != len(hashes):
        raise ValueError("response reused across studies")
    totals = summarize(calls)
    index = ["# DeepSeek Flash reviewer · consolidated execution",
             "The archive is a historical reference. New totals count each subsequent local request once, "
             "including failed attempts. Application diagnostics and C screens cannot qualify a complete reviewer.",
             table(("Study", "Result", "Science regressions on matched calls"),
                   [(f"[{s['title']}]({n}.md)", s["result"],
                     (", ".join(s["scientific_regressions"]) or "none") if s.get("comparison") else None)
                     for n, s in summaries.items()])]
    data = {"order": names, "runs": summaries, "new_totals": totals, "api_usd": 0}
    panels = [v for name, v in loaded.items() if name.startswith("q8-1214-ab-")]
    screens = [v for v in loaded.values() if v[0].get("phase") == "applications"]
    if len(panels) == len(screens) == 1:
        data["applications_1214"], sections = application_comparison(panels[0], screens[0])
        index.extend(sections)
    if calls:
        index.extend(["## New local inference", costs({"Campaign": totals}),
                      "Local API spend $0. Model-call time excludes server startup, installation and independent "
                      "grading waits. Individual reports give full session time and memory samples."])
    logs = [(n, s["server_tasks"]) for n, s in summaries.items() if "server_tasks" in s]
    if logs:
        index.extend(["## 1214 server logs",
                      table(("Study", "Client calls", "Launches", "Releases", "Context truncations", "Discrepancies"),
                            [(name, log["client_calls"], log["launches"], log["released"], log["truncated"],
                              len(log["issues"])) for name, log in logs])])
    index.append("[Execution data and comparisons](execution.json). Both reserved sets remain sealed.")
    out.mkdir()
    for name, page in {**reports, "index": "\n\n".join(index)}.items():
        with (out / f"{name}.md").open("x") as stream:
            stream.write(page + "\n")
    ab.write(out / "execution.json", data)
    return totals


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("runs", nargs="+")
    args = cli.parse_args()
    totals = publish(args.archive, args.runs, args.out)
    print(args.out / "index.md", totals["attempts"], "new attempts,", totals["call_seconds"], "model-call seconds")


if __name__ == "__main__":
    main()
