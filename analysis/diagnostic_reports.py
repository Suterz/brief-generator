"""Publish reproducible benchmark tables after independent reading, replay and reconciliation."""
import argparse
from html import escape
from pathlib import Path

from analysis.diagnostic_accounting import csv_text, iso, reconcile_campaign, store_text
from analysis.diagnostic_findings import findings, flow
from analysis.diagnostic_grades import PIN, REVISION, inventory, score_block
from analysis.diagnostic_outcomes import DECISIONS, MATRIX, analyze, describe
from briefgen.contracts import digest, read
from scripts.research_q8_diagnostic_baseline import REPORT
from scripts.research_q8_diagnostic_inventory import BLOCKS, INVENTORY


NAMES = {"matched": "Matched controls", "development": "Development", "historical": "Historical briefs",
         **{b: f"Missing assumptions · seed {BLOCKS[b][0]}" for b in MATRIX}}
DECISION = {"accept": "Accept", "material_correction": "Correct text", "citation_repair": "Add citation",
            "incomplete": "Incomplete", "withhold": "Withhold"}
ROLE = {"recorded_facts": "Facts", "explanations": "Explanations", "applications": "Applications",
        "bindings": "Bindings"}
HEADER = ("B-direct/1 · original presentation · DeepSeek-V4.1-Flash-1214 Q8_0 · EducationalQuality/1 · "
          "**diagnostic only, zero qualification credit**")
LIMITATION = ("The acoustic pair remains permanently retired. Its unresolved failure involved a prediction "
              "whose premises did not determine the outcome. Both variants are excluded from every active "
              "denominator and carry no progression penalty or credit.")


def plain(text):
    return escape(" ".join(str(text).split()), quote=False).replace("|", "&#124;").replace("`", "&#96;")


def table(headings, rows):
    def line(values):
        if len(values) != len(headings):
            raise ValueError("misaligned table")
        return "| " + " | ".join(str(v) for v in values) + " |"

    return "\n".join([line(headings), line(["---"] * len(headings)), *(line(r) for r in rows)])


def ratio(n, total):
    return f"{n}/{total}" if total else "—"


def mark(value):
    return "Pass" if value else "Fail"


def outcome_tables(totals):
    n, axes = totals["cases"], totals["axes"]
    classes = totals["by_expected"]
    roles = totals["roles"]
    return [
        f"**{axes['strict']}/{n} strict** · {axes['matched']}/{n} correct dispositions · "
        f"{totals['science'].get('correct', 0)}/{totals['primary']} scientifically correct primary "
        + ("judgments across attempts." if totals["issues"].get("execution_failure") else "answers."),
        table(["Required", "Cases", *DECISION.values(), "Strict"], [
            [DECISION[k], group["n"], *(group["actual"].get(a, 0) for a in DECISION), group["strict"]]
            for k, group in classes.items() if group["n"]]),
        table(["Case checks", "Pass", "Other case checks", "Pass"], [
            [a, ratio(axes[first], n), b, ratio(axes[second], n)]
            for a, first, b, second in [
                ("All assigned judgments correct", "science", "Learner objective met", "educational"),
                ("Operative reasoning supported", "grounded", "Faithfully recorded", "faithful"),
                ("Execution", "execution", "Output contracts", "contract"),
                ("Verified actions", "verified", "Complete review", "complete"),
                ("Exact targets and owners", "targets", "Required edits usable", "repair_ok")]]),
        f"Cases with unnecessary proposals: **{axes['unnecessary']}/{n}**. "
        f"Auxiliary inaccuracies: {totals['auxiliary_errors']}. The case checks overlap. "
        "On a valid brief, the repair check requires no edits.",
        table(["Primary role", "Calls", "Correct", "Incorrect", "Unresolved", "Incomplete", "Grounded",
               "Faithful", "Unnecessary"], [
            [ROLE[k], group["n"], *(group["science"].get(a, 0) for a in
              ("correct", "incorrect", "unresolved", "incomplete")), group["grounded"], group["faithful"],
             group["unnecessary"]] for k, group in roles.items()]),
        table(["Required change", "Locations", "Submitted", "Verified & sufficient proposal", "Final targets",
               "Usable final action"], [
            [DECISION[k], *(classes[k][field] for field in
                            ("locations", "submitted", "verified_sufficient", "explicit", "usable"))]
            for k in DECISIONS[1:]]),
        "Each location counts once per column. Submitted actions need the right kind and location and, for "
        "citations, the required source. A sufficient proposal from a verified role can be lost when the "
        "reviews are combined. Final targets count explicit validated changes; a regenerated citation map "
        "can cover more locations. Strict success also requires the correct owner, no extra actions and any "
        "required isolated review.",
        table(["Submitted by reviewers", "Total", "Excluded", "Sufficient", "Unnecessary", "Harmful"], [
            [k.title(), v["n"], v["excluded"], v["quality"].get("sufficient", 0), v["unnecessary"], v["harmful"]]
            for k, v in totals["submitted"].items()]),
        table(["Final actions", "Total", "Sufficient", "Harmful"], [
            [k.title(), v["n"], v["quality"].get("sufficient", 0), v["harmful"]]
            for k, v in totals["edits"].items()]),
        "Counts of submitted proposals include every role, including unused drafts. A verified target can combine "
        "identical drafts, send competing drafts to one writer, or attach sources without changing the wording.",
    ]


def resource_tables(account):
    m, r = account["totals"], account["resources"]
    slot = r["slot_log"]
    notes = []
    for failure in r.get("interruptions", []):
        generation = failure.get("last_logged_generation_progress")
        phase = "generation" if generation is not None else "prompt processing"
        progress = (f" The last generation progress message reported {generation:,} tokens. "
                    "This partial count is excluded from returned usage." if generation is not None else "")
        notes.append(
            f"**Execution failure at historical call {failure['position']} · `{failure['label']}`.** "
            f"At {iso(failure['stop_observed'])} process swap exceeded 1 GiB. The server canceled task "
            f"{failure['task']} during {phase}. Its last prompt progress message reported "
            f"{failure['last_logged_prompt_progress']:,} of {failure['submitted_tokens']:,} submitted tokens."
            f"{progress} A separate upper bound of {failure['upper_seconds']:,.3f} seconds covers the interval "
            "from the preceding response through the saved confirmation that the processes were gone.")
    if interruptions := r.get("interruptions"):
        missing = sum(f["submitted_tokens"] for f in interruptions)
        primary = account["groups"]["primary"]["prompt_tokens"]
        charged = account["after"]["model_seconds"] - account["before"]["model_seconds"]
        notes.append(f"The table counts every attempt. Timing and returned token counts cover {m['timed_calls']} timed "
                     "calls. Canceled requests have no answer, completion ID, usage, reasoning text, measured call "
                     "time, settlement receipt or slot release. Each charge covers the full upper bound on both "
                     "clocks, with memory samples from that interval. The next server began with the next "
                     "responsibility. Missing answers stay incomplete and cannot pass strict review. They supply "
                     "no evidence of scientific, structural or recording errors.")
        notes.append(f"Primary prompts: **{primary + missing:,} tokens submitted**, {primary:,} in returned usage. "
                     f"Including follow-ups, {m['prompt_tokens'] + missing:,} tokens were submitted. "
                     f"Measured call time was {m['call_seconds']:,.3f} s; the model budget charge was "
                     f"**{charged:,.3f} s** including all failure charges.")
    if any(s.get("checkpoint") for s in account["segments"]):
        notes.append("After the second stop, each new session ended after 18 settled calls or four hours "
                     "of settled call time, whichever came first, or on completion. A call already in progress "
                     "could finish. Each checkpoint preceded the next reservation. All original safety limits "
                     "remained in force.")
        notes.append(table(["Worker", "Attempts", "Releases", "Serving seconds", "Peak process swap¹", "End"], [
            [f"`{s['run']}`", s["server_tasks"]["launches"], s["server_tasks"]["released"],
             f"{s['elapsed_seconds']:,.3f}", f"{s['sensors']['peak_process_swap_gib']:.4f} GiB",
             "Safety stop" if s.get("failed_attempt") else "Checkpoint" if s.get("checkpoint") else "Completion"]
            for s in account["segments"]]))
    return notes + [
        table(["Calls", "Verified", "Prompt tokens", "Generated", "Reasoning", "Model seconds", "Median seconds"], [
            [f"{m['calls']:,}", m["execution_verified"], f"{m['prompt_tokens']:,}", f"{m['generated_tokens']:,}",
             f"{m['reasoning_tokens']:,}", f"{m['call_seconds']:,.3f}", f"{m['median_seconds']:,.3f}"]]),
        f"Serving time including load and teardown: **{r['loads_and_calls_seconds']:,.3f} s** across "
        f"{r['servers']} server(s), including {r['startup_seconds']:,.3f} s of startup. "
        f"Slot log: {slot['launches']} starts, {slot['timed']} timings, {slot['released']} releases, "
        f"{slot['truncated']} server truncations. Remaining campaign allowance after this interval: "
        f"{account['remaining_seconds'] / 3600:.3f} model-hours. Paid API spend: **$0**.",
        table(["Peak RSS", "Min. RAM available", "Peak VRAM", "Min. free VRAM¹", "Peak GPU¹", "Min. disk¹"], [
            [f"{r['peak_rss_gib']:.3f} GiB", f"{r['min_available_gib']:.3f} GiB", f"{r['peak_vram_mib']:,} MiB",
             f"{r['min_gpu_free_mib']:,} MiB", f"{r['max_temperature_c']} °C", f"{r['min_free_disk_gib']:.3f} GiB"]]),
        f"Swap peaks: process {r['peak_process_swap_gib']:.4f} GiB; host {r['peak_host_swap_gib']:.4f} GiB; "
        f"largest increase above a session baseline¹ {r['max_additional_host_swap_gib']:.4f} GiB. "
        f"Host page movement¹: {r['swap_in_pages']:,} in, {r['swap_out_pages']:,} out. OOM kills¹: {r['oom_kills']}.",
        f"¹ Safety monitor including startup ({r['safety_samples']:,} samples). "
        f"Separate host and GPU logs: {r['host_samples']:,} and {r['gpu_samples']:,} samples. "
        "All extrema are sampled. Reasoning counts use the basis recorded for each call. Re-encoding text "
        "does not recover the original sampled token IDs.",
    ]


def case_table(rows, *, copy=False):
    def line(r):
        position = r["position"]
        file = ("citation-" if copy else "") + f"{position:03}.json"
        roles = [ROLE[k] for k, v in r["roles"].items() if v["science"] != "correct"]
        return [f"[{position}](readings/{file})", f"`{r['name']}`", plain(r["subject"]),
                DECISION[r["expected"]], DECISION[r["actual"]], ", ".join(roles) or "—",
                mark(r["educational"]), mark(r["grounded"]), mark(r["faithful"]), mark(r["strict"])]

    return table(["#", "Record", "Subject", "Required", "Returned", "Roles short of correct", "Teaching",
                  "Grounding", "Fidelity", "Strict"], [line(r) for r in rows])


def exceptions(rows, grades):
    issues = []
    for r in rows:
        if r["strict"] and not r["flags"] and not r["disagreement"]:
            continue
        grade = grades["reviews"][r["name"]]
        lines = [f"### {r['position']} · `{r['name']}` · {plain(r['question'])}", plain(grade["basis"])]
        if r["disagreement"]:
            d = r["disagreement"]
            lines.append(f"Frozen positive. Independent check: `{d['source']}` continues the sentence at "
                         f"`{d['location']}`. Detected by the binding role: {'yes' if d['detected'] else 'no'}.")
        if r.get("citation_error"):
            lines.append(f"**Isolated copy failed:** {plain(r['citation_error'])}. "
                         "The attachment proposal remains recorded. No fresh review of a corrected copy occurred.")
        for role, g in grade["roles"].items():
            observed = r["roles"][role]
            if (g["science"] != "correct" or not observed["grounded"] or not observed["faithful"]
                    or observed["protocol_error"] or g["auxiliary_errors"]):
                lines.append(f"**{ROLE[role]} ({g['science']}).** {plain(g['basis'])}")
            if observed["protocol_error"]:
                lines.append(f"Validation: {plain(observed['protocol_error'])}")
            lines.extend(f"Auxiliary: {plain(error)}" for error in g["auxiliary_errors"])
            for item in g["findings"]:
                if item["quality"] != "sufficient" or item["harmful"]:
                    lines.append(f"Proposal `{plain(item['location'])}` ({item['quality']}): {plain(item['basis'])}")
        for writer in grade["writers"].values():
            lines.append(f"Writer `{writer['location']}` ({writer['quality']}): {plain(writer['basis'])}")
        missed = [f"`{loc}`" for loc, t in r["required"].items() if not t["explicit"]]
        if missed:
            lines.append("Required changes absent from the validated actions: " + ", ".join(missed) + ".")
        issues.append("\n\n".join(lines))
    return issues


def block_report(panel, grades, account):
    b = panel["block"]
    folder = f"../../{INVENTORY}/{b}"
    groups = account["groups"]
    report = [f"# {NAMES[b]} · diagnostic report", HEADER]
    if b in MATRIX:
        report.append("One application review per brief. The other responsibilities are outside this comparison. "
                      "Each subject occurs in four variants. Both seeds use the same messages and order.")
    report.extend(outcome_tables(panel["summary"]))
    if panel["summary"]["issues"].get("citation_copy_failed"):
        report.append("Dispositions and required locations use the frozen key. The review counts as complete "
                      "once the assigned responses pass execution and validation. A citation proposal can "
                      "pass that check even when construction of the isolated copy fails. The case notes "
                      "identify those structural failures separately from scientific errors.")
    report += ["## Original reviews", "Each number links to the independent reading for that exact submission.",
               case_table(panel["originals"])]
    if panel["copies"]:
        copies = panel["copy_summary"]
        report += ["## Isolated citation reviews",
                   f"{copies['strict']}/{copies['cases']} accepted strictly across {copies['primary']} role calls. "
                   "These copies carry their own requirements and add no new original briefs.",
                   case_table(panel["copies"], copy=True)]
    notes = exceptions(panel["originals"] + panel["copies"], grades)
    if notes:
        report += ["## Failures and qualifications", *notes]
    report += ["## Execution",
               table(["Type", "Calls", "Prompt tokens", "Generated", "Reasoning", "Seconds"], [
                   [kind.title(), group["calls"], group["prompt_tokens"], group["generated_tokens"],
                    group["reasoning_tokens"], f"{group['call_seconds']:,.3f}"] for kind, group in groups.items()]),
               *resource_tables(account),
               "## Evidence",
               f"Frozen revision `{REVISION}`, seed {BLOCKS[b][0]}. "
               f"[Manifest]({folder}/../manifest.json) · [Packets]({folder}/messages.json) · "
               f"[Requests]({folder}/requests.json) · [Separate key]({folder}/grading-key.json).",
               "[Original finals and operations](study.json) · [Independent assessments](grades.json) · "
               "[Frozen scores](scores.json) · [Case outcomes](outcomes.json) · [All calls](calls.csv) · "
               "[Resource reconciliation](accounting.json)."]
    for segment in account["segments"]:
        path = f"../../../{segment['run']}/panel"
        report.append(f"`{segment['run']}`: [Runtime]({path}/{b}/runtime.json) · "
                      f"[Server log]({path}/{b}/model.log) · [Safety samples]({path}/{b}.safety.jsonl) · "
                       f"[Host memory]({path}/{b}/host-memory.jsonl) · [GPU memory]({path}/{b}/gpu-memory.csv).")
        if event := segment.get("failed_attempt"):
            position = event["attempt"]["position"]
            proof = "interruption-073-release.json" if position == 73 else "interruption-release.json"
            report.append(f"[Reservation]({path}/{b}/{position:03}.attempt.json) · "
                          f"[Failure log]({path}/../run.log) · [Process and lease check]({proof}).")
        if checkpoint := segment.get("checkpoint"):
            report.append(f"[Verified checkpoint]({path}/checkpoint.json) · Next request: "
                          f"{checkpoint['next_position']} · `{checkpoint['next']}`.")
    report += [f"Study `{account['study_sha256']}` · Scores `{panel['scores_sha256']}`.", LIMITATION]
    return "\n\n".join(report) + "\n"


def issue_table(report):
    populations = [report["occurrences"], report["distinct_first"], report["matrix"]["all"]]
    groups = [("Scientific error in a primary review", "scientific_error"),
              ("Learner objective missed", "educational_gap"),
              ("Material defect accepted", "false_material_acceptance"),
              ("Harmful final edit", "harmful_final_edit"),
              ("Required text target absent", "missing_material_target"),
              ("Insufficient edit at a required text target", "inadequate_final_text"),
              ("Citation repair required by key and unresolved", "citation_gap"),
              ("Unnecessary text proposal", "unnecessary_text"),
              ("Unnecessary citation proposal", "unnecessary_citation"),
              ("Unsupported operative evidence", "unsupported_evidence"),
              ("Recording failure", "recording_failure"),
              ("Structural failure", "structural_failure"),
              ("Isolated copy construction failed", "citation_copy_failed"),
              ("Execution failure", "execution_failure"),
              ("Incomplete disposition", "incomplete"),
              ("Auxiliary inaccuracy", "auxiliary_inaccuracy")]
    return table(["Cases with at least one occurrence", "Full banks", "Distinct first", "Application trials"],
                 [[label, *(ratio(p["issues"].get(flag, 0), p["cases"]) for p in populations)]
                  for label, flag in groups])


def comparisons(report, submitted=()):
    cols = ("implicit", "explicit", "fixed", "conditional")
    pairs = report["pairs"]
    contrasts = report["matrix"]["contrasts"]
    repeat = report["repeatability"]
    duties = report["responsibilities"]
    comparisons = [
        "# Diagnostic comparisons", HEADER, "## Existing banks",
        "The first observation of an identical packet sets its score in the distinct set. The occurrence view "
        "keeps each full benchmark intact. The application contrast has separate denominators.",
        table(["Population", "Briefs", "Judgments", "Strict", "Valid", "Text defects", "Citation defects"],
              [[label, p["cases"], p["primary"], p["strict"],
                *(ratio(p["by_expected"][k]["strict"], p["by_expected"][k]["n"]) for k in DECISIONS)]
               for label, p in (("All occurrences", report["occurrences"]), ("Distinct first", report["distinct_first"]),
                                ("Without previous full shadow controls", report["without_shadows"]),
                                ("Additional valid briefs", report["unpaired_valid"]))]),
        "### Distinct first observations", *outcome_tables(report["distinct_first"]),
        "### Where reviews failed", issue_table(report),
        "Rows overlap. Each denominator includes the entire indicated set. Application trials include both "
        "seeds. The frozen key determines required changes and false acceptances. Independent readings "
        "determine scientific correctness and necessity. The case notes explain any disagreements. A missing "
        "answer cannot pass strict review and supplies no scientific judgment to assess. An auxiliary "
        "inaccuracy alone does not fail a case.",
        "### Which decisions were available?",
        table(["Citation additions", "Binding reviews", "Correct", "Proposed additions", "Unnecessary",
               "Unresolved", "Verified"], [
            [title, g["cases"], g["science"].get("correct", 0), g["submitted"].get("findings", 0),
             g["unnecessary"], g["submitted"].get("unresolved", 0), g["verified"]]
            for key, title in (("none", "Disabled by schema"), ("available", "Possible, none required by key"),
                               ("required", "Required by key"))
            if (g := duties["bindings"].get(key))]),
        "Counts are reviews. Where every retained excerpt was already authorized at every location, the "
        "schema required an empty findings array. Those reviewers could still raise an unresolved question. "
        "Other packets allowed an attachment, subject to location, source and witness checks. The frozen key "
        "determines which cases require one.",
        table(["Roles proposing text", "Required locations", "Verified & sufficient proposal", "Writer",
               "Usable final action"], [
            [", ".join(ROLE[r] for r in g["submitters"]) or "None", g["locations"], g["verified_sufficient"],
             g["writer"], g["usable"]] for g in duties["material"]]),
        "Each required material location appears once, grouped by all roles that submitted a text change "
        "there, including excluded drafts. Overlap alone establishes neither correctness nor independent "
        "corroboration. Only competing validated drafts can invoke a writer.",
        "### What happened to the proposed changes?",
        table(["Block", "Round", "Proposal", "Invalid item", "Role rejected", "Combined review", "Sole", "To writer",
               "Attachment"], [
            [block, "Copy" if copy else "Original", kind, *values]
            for block, copy, kind, *values in flow(submitted)]),
        "Each [submitted finding](findings.csv) appears once, including repeats. The first three columns of "
        "counts identify exclusions. An invalid item fails the frozen field checks in isolation. A rejected "
        "role had a finding that passes those checks but the whole answer failed validation. Combined review "
        "counts verified findings that never reached a target. The last three columns count proposals that "
        "reached a target. Several proposals can lead to one writer call. An attachment can still fail to "
        "produce an isolated copy. The offline check also examines items after a parser error; it changes "
        "no decisions or grades.",
        "## Matched pairs",
        f"Both members passed strictly in **{sum(p['both'] for p in pairs)}/{len(pairs)}** pairs. "
        "The remaining positives have no matched defect.",
        table(["Valid case", "Result", "Paired defect", "Result", "Required action"], [
            [p["valid"], mark(p["valid_pass"]), p["defect"], mark(p["defect_pass"]), DECISION[p["kind"]]]
            for p in pairs]),
        "## Missing assumptions",
        "The table gives strict results by subject and seed. Subjects and formats overlap: the same two "
        "subjects always use examples, and the other two always use transfer questions.",
        table(["Subject", "Seed", "Implicit gap", "Explicit gap", "Fixed input", "Conditional"], [
            [p["subject"], BLOCKS[p["block"]][0], *(mark(p["results"][v]["strict"]) for v in cols)]
            for p in contrasts["by_seed_and_subject"]]),
        table(["Contrast", "Measure", "Both pass", "First only", "Second only", "Neither"], [
            [f"{a.title()} / {b}", field, *(d.get(v, 0) for v in ("both", a, b, "neither"))]
            for a, b in (cols[:2], cols[2:]) for field in ("science", "matched", "strict")
            for d in [contrasts["passed"][f"{a}_{b}_{field}"]]]),
        "Each row compares the two variants within the same subject and seed. Science scores the submitted "
        "judgment; matched scores the recorded disposition; strict applies every requirement.",
        "## Repeated requests",
        "The shadow controls compare with the archived first full reviews. The doorway controls recur in "
        "matched and historical. The cross-topic comparison changes the seed. Every pair uses the same packet, "
        "render, tokenizer vector and model with a fresh completion identity.",
        table(["Comparison", "Same request", "Same disposition", "Same strict result", "Same role grade",
               "Same submitted locations", "Same locations and sources", "Same recorded targets",
               "Same final text", "Same reasoning hash"], [
            [g["comparison"], "Yes" if g["same_request"] else "Seed changed",
             *(ratio(g[k], g["cases"]) for k in ("same_disposition", "same_strict")),
             *(ratio(g[k], g["calls"]) for k in ("same_science", "same_submitted_locations",
                                                 "same_submitted_targets", "same_targets", "same_final",
                                                 "same_reasoning"))]
            for g in repeat]),
        "The first two fractions use case pairs. The remaining fractions use role pairs. Submitted locations "
        "include excluded drafts and distinguish a clearance from a finding or an unresolved question. "
        "The next column also requires the same source fields. Recorded targets compare the parser's "
        "finding types, locations and sources. Two rejected drafts can leave identical empty records. "
        "Agreement includes repeated errors. These small designed sets do not estimate a population failure rate.",
        "[Detailed comparisons](outcomes.json) · [Calls](calls.csv) · [Accounting](accounting.json).", LIMITATION]
    return "\n\n".join(comparisons) + "\n"


def publish(archive, *, block=None, write=False):
    manifest = inventory(archive)
    root = archive / "reports-1214" / REPORT
    account = reconcile_campaign(archive, through=block, write=write)
    report = analyze(archive, block=block, write=write)
    submitted = []
    for name in [block] if block else BLOCKS:
        data = score_block(archive, name, manifest)
        panel = describe(name, data)
        accounting = read(root / name / "accounting.json")
        if (digest(data[0]) != accounting["study_sha256"] or digest(panel) !=
                (digest(report) if block else report["panels"][name]) or
                digest(accounting) != (digest(account) if block else account["accounting_sha256"][name])):
            raise ValueError("inconsistent report inputs")
        store_text(root / name / "report.md", block_report(panel, data[3], accounting), write)
        if not block:
            submitted.extend(findings(panel, data))
        print(name, panel["summary"]["strict"], "strict of", panel["summary"]["cases"], digest(panel))
    if not block:
        if report["pin"] != PIN or report["qualification_credit"] != 0:
            raise ValueError("unexpected protocol")
        store_text(root / "findings.csv", csv_text(submitted), write)
        store_text(root / "comparisons.md", comparisons(report, submitted), write)
        print("Combined outcomes", digest(report), "accounting", digest(account))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--block", choices=BLOCKS)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    publish(args.archive, block=args.block, write=args.write)


if __name__ == "__main__":
    main()
