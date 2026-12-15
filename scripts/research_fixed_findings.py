"""Check deterministic research dispositions from native focused task responses."""
import argparse
from collections import Counter
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.evidence_refs import resolve_quote
from scripts.evaluate_brief_workflow import source_fragments
from scripts.research_capacity import development_cases
from scripts.research_focused_review import COMMON, TASKS
from scripts.research_fixed_suite import FIXED_TASKS
from scripts.research_holistic import frozen_cases, run, verify_replay


OUTPUT = """Use only these lines in your final answer (no markdown or additional commentary).
If there is no finding within this task, output exactly CLEAR.
For a material correction, one line per finding:
MATERIAL|claim ID from citation_map|authorized source ID or -|why the claim fails|smallest sufficient replacement
For a citation-only correction, one line per finding:
CITATION|claim ID from citation_map|retained but unauthorized excerpt ID|short exact witness from that excerpt|why that binding is needed
If a material question is unresolved, output WITHHOLD|specific reason.
Do not report optional refinements or duplicate findings in the same task."""
QUALITATIVE_SCOPE = (
    "An isolated factual assertion is not a causal link or generalization. Leave checking its source "
    "binding to the citation task. Do not infer falsehood from absence of support in its authorized "
    "excerpt; require an identifiable erroneous inference before asking to rewrite a conclusion."
)
PROSE_SCOPE = (
    "Before asking for a material rewrite, state which substantive conclusion or scope relevant to "
    "the original educational question would be wrong. Do not require a more literal source phrase "
    "when the existing wording is an accurate educational simplification."
)
FRAGMENT_OUTPUT = OUTPUT.replace("short exact witness from that excerpt",
                                 "exact fragment ID from that excerpt's provided fragments")
DEVELOPMENT_PANEL = {
    "history", "engineering", "gardening", "physics", "agriculture",
    "ecology", "urban-geography", "cartography",
}


def with_fragments(packet):
    excerpts = packet["retained_excerpts"]
    fragments = source_fragments({row["id"]: row["quote"] for row in excerpts})
    transformed = {**packet, "retained_excerpts": [
        {**{key: value for key, value in row.items() if key != "quote"},
         "fragments": [{"id": ref, "quote": fragment["quote"]}
                       for ref, fragment in fragments.items() if fragment["span"] == row["id"]]}
        for row in excerpts
    ]}
    return transformed, fragments


def authorized_source(source, authorized, excerpts):
    if source == "-" or source in authorized:
        return source
    # A document identifier is usable only when it cannot select among excerpts.
    retained_ids = {row["id"] for row in excerpts}
    matches = [row["id"] for row in excerpts if row.get("source_id") == source]
    if source not in retained_ids and len(matches) == 1 and matches[0] in authorized:
        return matches[0]
    raise ValueError("material finding uses an unauthorized or ambiguous source")


def resolve_witness(excerpt, quote, *, presentation_quotes=False):
    offsets = resolve_quote(excerpt, quote)
    if offsets is None and presentation_quotes and (
        (quote.startswith("“") and quote.endswith("”")) or
        (quote.startswith('"') and quote.endswith('"'))
    ):
        offsets = resolve_quote(excerpt, quote[1:-1])
    return offsets


def finding_from_fields(kind, location, source, first, last, packet, *, fragments=None, presentation_quotes=False):
    binding = packet["citation_map"].get(location)
    if binding is None:
        raise ValueError("unknown claim location")
    authorized = set().union(*binding.values())
    if kind == "MATERIAL":
        bound = authorized_source(source, authorized, packet["retained_excerpts"])
        item = {"kind": "material_correction", "location": location, "source": bound,
                "reason": first, "replacement": last}
        if source != bound:
            item["reported_source"] = source
        return item
    if kind != "CITATION":
        raise ValueError("unknown finding type")
    retained = [row["quote"] for row in packet["retained_excerpts"] if row["id"] == source]
    if source in authorized or len(retained) != 1:
        raise ValueError("citation repair must supply a retained unbound source")
    if fragments is None:
        offsets = resolve_witness(retained[0], first, presentation_quotes=presentation_quotes)
    else:
        fragment = fragments.get(first)
        if fragment is None or fragment["span"] != source:
            raise ValueError("citation fragment ID is not bound to the reported excerpt")
        start, end = fragment["start"], fragment["end"]
        if not 0 <= start < end <= len(retained[0]) or retained[0][start:end] != fragment["quote"]:
            raise ValueError("citation fragment does not match the original excerpt")
        offsets = (start, end)
    if offsets is None:
        raise ValueError("citation witness is not uniquely present in the original excerpt")
    return {"kind": "citation_repair", "location": location, "source": source,
            "witness_offsets": offsets, "reason": last}


def parse_findings(text, packet, *, fragments=None, presentation_quotes=False):
    lines = text.strip().splitlines()
    if lines == ["CLEAR"]:
        return []
    if len(lines) == 1 and lines[0].startswith("WITHHOLD|") and lines[0][9:].strip():
        return [{"kind": "withhold", "reason": lines[0][9:].strip()}]
    if not lines:
        raise ValueError("missing task result")
    findings = []
    for line in lines:
        fields = [value.strip() for value in line.split("|", 4)]
        if len(fields) != 5 or not all(fields):
            raise ValueError("invalid finding line")
        findings.append(finding_from_fields(*fields, packet, fragments=fragments,
                                            presentation_quotes=presentation_quotes))
    return findings


def decide(task_results):
    if any(not row["verified"] for row in task_results):
        return "incomplete"
    findings = [finding for row in task_results for finding in row["findings"]]
    materials = {item["location"] for item in findings if item["kind"] == "material_correction"}
    citations = {item["location"] for item in findings if item["kind"] == "citation_repair"}
    if materials & citations:
        return "withhold"
    kinds = {finding["kind"] for finding in findings}
    for kind in ("withhold", "material_correction", "citation_repair"):
        if kind in kinds:
            return kind
    return "accept"


def applicable(task, packet):
    if task != "worked_examples":
        return True
    body = packet["complete_brief"]
    return body["example"] is not None or body["transfer"] is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--development", type=Path)
    parser.add_argument("--historical-manifest", type=Path)
    parser.add_argument("--historical-topics", default="28")
    parser.add_argument("--historical-source-guard", action="store_true",
                        help="Use validated citation fragments and the historical materiality instruction")
    parser.add_argument("--historical-sampling-guard", action="store_true",
                        help="Use the verified temperature intervention only on the qualitative task")
    parser.add_argument("--qualitative-scope-replay", type=Path,
                        help="Prior four-case routing screen; rerun only the role with the changed scope")
    development_mode = parser.add_mutually_exclusive_group()
    development_mode.add_argument("--development-screen", action="store_true",
                                  help="Run the frozen eight-pair development panel with narrowed qualitative scope")
    development_mode.add_argument("--development-remainder-from", type=Path,
                                  help="Run remaining development cases after the verified eight-pair screen")
    args = parser.parse_args()
    if bool(args.development) == bool(args.historical_manifest):
        parser.error("select either frozen development packets or a historical manifest")
    if args.historical_source_guard and not args.historical_manifest:
        parser.error("historical source guard requires the historical manifest")
    if args.historical_sampling_guard and not args.historical_source_guard:
        parser.error("historical sampling guard requires the tested historical source guard")
    if args.historical_manifest and (args.development_screen or args.development_remainder_from
                                     or args.qualitative_scope_replay):
        parser.error("historical screen cannot be combined with development selection or replay")
    if (args.development_screen or args.development_remainder_from) and args.qualitative_scope_replay:
        parser.error("the new development panel cannot reuse the four-case screen")
    if args.historical_manifest:
        packets, selected = frozen_cases(args.root, read(args.historical_manifest), args.historical_topics)
    else:
        commitments = read(Path(__file__).resolve().parents[1] / "benchmarks/holistic-commitments.json")
        development, key = development_cases(args.development, commitments["development"])
        if args.development_remainder_from:
            subjects = {row["subject"] for row in key.values()} - DEVELOPMENT_PANEL
        else:
            subjects = DEVELOPMENT_PANEL if args.development_screen else {"weather", "library-science"}
        selected = {case: row for case, row in key.items() if row["subject"] in subjects}
        if any(sum(row["subject"] == subject for row in selected.values()) != 2 for subject in subjects):
            raise ValueError("expected complete pairs on every selected development subject")
        packets = {case: development[case] for case in selected}
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", selected)
    config = {"packets_sha256": digest(packets), "tasks": list(FIXED_TASKS),
              "completion_limit": 11800, "context": 24576, "reasoning_budget": 10000,
              "effort": "low", "output_contract_sha256": digest(OUTPUT)}
    if args.qualitative_scope_replay:
        if read(args.qualitative_scope_replay / "config.json") != config:
            raise ValueError("prior experiment does not match the frozen four-case configuration")
        config["qualitative_scope_sha256"] = digest(QUALITATIVE_SCOPE)
        config["reuse_from"] = str(args.qualitative_scope_replay)
    if args.development_screen or args.development_remainder_from or args.historical_manifest:
        config["qualitative_scope_sha256"] = digest(QUALITATIVE_SCOPE)
    if args.historical_manifest:
        config["historical_manifest_sha256"] = digest(read(args.historical_manifest))
    if args.historical_source_guard:
        config.update(prose_scope_sha256=digest(PROSE_SCOPE), fragment_output_sha256=digest(FRAGMENT_OUTPUT))
    if args.historical_sampling_guard:
        config["task_temperature"] = {"qualitative_links": 1.0}
    if args.development_remainder_from:
        previous = args.development_remainder_from
        prior_key = {case: row for case, row in key.items() if row["subject"] in DEVELOPMENT_PANEL}
        prior_packets = {case: development[case] for case in prior_key}
        prior_config = {**config, "packets_sha256": digest(prior_packets)}
        if (read(previous / "config.json") != prior_config
                or read(previous / "grading-key.json") != prior_key
                or set(read(previous / "summary.json")["dispositions"]) != set(prior_key)):
            raise ValueError("prior screen is not the completed, matching eight-pair run")
        config["remainder_of_sha256"] = digest(read(previous / "summary.json"))
    save(args.out / "config.json", config)
    reports = {case: {} for case in packets}
    for task in FIXED_TASKS:
        active = {case: packet for case, packet in packets.items() if applicable(task, packet)}
        out = args.out / task
        instruction = f"{COMMON}\n\nVerification task: {TASKS[task]}"
        if config.get("qualitative_scope_sha256") and task == "qualitative_links":
            instruction += f"\n{QUALITATIVE_SCOPE}"
        if args.historical_source_guard and task == "prose_bindings":
            instruction += f"\n{PROSE_SCOPE}"
        if args.historical_source_guard and task == "declared_fact_bindings":
            prepared = {case: with_fragments(packet) for case, packet in active.items()}
            presented = {case: value[0] for case, value in prepared.items()}
            fragments = {case: value[1] for case, value in prepared.items()}
            instruction += f"\n\n{FRAGMENT_OUTPUT}"
        else:
            presented, fragments = active, {}
            instruction += f"\n\n{OUTPUT}"
        reused = bool(active and args.qualitative_scope_replay and task != "qualitative_links")
        if reused:
            out = args.qualitative_scope_replay / task
            verify_replay(out, active, instruction=instruction)
            captures = read(out / "metrics.json")
            if set(captures) != set(active):
                raise ValueError("prior task's capture inventory does not match")
        elif active:
            captures = run(args.root, out, "deepseek", 24576, presented, instruction=instruction,
                           reasoning_budget=10000, completion_limit=11800, reasoning_effort="low",
                           temperature=config.get("task_temperature", {}).get(task, 0))
        else:
            captures = {}
        for case, packet in packets.items():
            if case not in active:
                result = {"verified": True, "skipped_not_applicable": True, "findings": [], "call_seconds": 0}
            else:
                capture = captures[case]
                result = {"verified": capture["scorable"], "findings": [], "call_seconds": capture.get("wall_seconds", 0),
                          "reused": reused}
                if capture["scorable"]:
                    raw = read(out / f"{case}.response.json")["choices"][0]["message"]["content"]
                    try:
                        result["findings"] = parse_findings(raw, packet, fragments=fragments.get(case))
                    except ValueError as error:
                        result.update(verified=False, error=str(error))
                else:
                    result["error"] = capture["status"]
            reports[case][task] = result
        save(args.out / "task-results.json", reports)
    dispositions = {case: decide(rows.values()) for case, rows in reports.items()}
    save(args.out / "summary.json", {"dispositions": dispositions,
                                    "counts": dict(Counter(dispositions.values())),
                                    "call_seconds": sum(row["call_seconds"] for rows in reports.values()
                                                        for row in rows.values()),
                                    "new_call_seconds": sum(row["call_seconds"] for rows in reports.values()
                                                            for row in rows.values() if not row.get("reused"))})


if __name__ == "__main__":
    main()
