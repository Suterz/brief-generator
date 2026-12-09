"""Check deterministic research dispositions from native focused task responses."""
import argparse
from collections import Counter
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.evidence_refs import resolve_quote
from scripts.research_capacity import development_cases
from scripts.research_focused_review import COMMON, TASKS
from scripts.research_fixed_suite import FIXED_TASKS
from scripts.research_holistic import run


OUTPUT = """Use only these lines in your final answer (no markdown or additional commentary).
If there is no finding within this task, output exactly CLEAR.
For a material correction, one line per finding:
MATERIAL|claim ID from citation_map|authorized source ID or -|why the claim fails|smallest sufficient replacement
For a citation-only correction, one line per finding:
CITATION|claim ID from citation_map|retained but unauthorized excerpt ID|short exact witness from that excerpt|why that binding is needed
If a material question is unresolved, output WITHHOLD|specific reason.
Do not report optional refinements or duplicate findings in the same task."""


def parse_findings(text, packet):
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
        kind, location, source, first, last = fields
        binding = packet["citation_map"].get(location)
        if binding is None:
            raise ValueError("unknown claim location")
        authorized = set().union(*binding.values())
        if kind == "MATERIAL":
            if source != "-" and source not in authorized:
                raise ValueError("material finding uses an unauthorized source")
            item = {"kind": "material_correction", "location": location, "source": source,
                    "reason": first, "replacement": last}
        elif kind == "CITATION":
            retained = [row["quote"] for row in packet["retained_excerpts"] if row["id"] == source]
            if source in authorized or len(retained) != 1:
                raise ValueError("citation repair must supply a retained unbound source")
            offsets = resolve_quote(retained[0], first)
            if offsets is None:
                raise ValueError("citation witness is not uniquely present in the original excerpt")
            item = {"kind": "citation_repair", "location": location, "source": source,
                    "witness_offsets": offsets, "reason": last}
        else:
            raise ValueError("unknown finding type")
        findings.append(item)
    return findings


def decide(task_results):
    if any(not row["verified"] for row in task_results):
        return "incomplete"
    kinds = {finding["kind"] for row in task_results for finding in row["findings"]}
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
    for name in ("root", "out", "development"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    commitments = read(Path(__file__).resolve().parents[1] / "benchmarks/holistic-commitments.json")
    development, key = development_cases(args.development, commitments["development"])
    selected = {case: row for case, row in key.items() if row["subject"] in {"weather", "library-science"}}
    if len(selected) != 4:
        raise ValueError("expected two complete development pairs")
    packets = {case: development[case] for case in selected}
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", selected)
    save(args.out / "config.json", {"packets_sha256": digest(packets), "tasks": list(FIXED_TASKS),
                                    "completion_limit": 11800, "context": 24576,
                                    "reasoning_budget": 10000, "effort": "low",
                                    "output_contract_sha256": digest(OUTPUT)})
    reports = {case: {} for case in packets}
    for task in FIXED_TASKS:
        active = {case: packet for case, packet in packets.items() if applicable(task, packet)}
        out = args.out / task
        captures = run(args.root, out, "deepseek", 24576, active,
                       instruction=f"{COMMON}\n\nVerification task: {TASKS[task]}\n\n{OUTPUT}",
                       reasoning_budget=10000, completion_limit=11800, reasoning_effort="low") if active else {}
        for case, packet in packets.items():
            if case not in active:
                result = {"verified": True, "skipped_not_applicable": True, "findings": [], "call_seconds": 0}
            else:
                capture = captures[case]
                result = {"verified": capture["scorable"], "findings": [], "call_seconds": capture.get("wall_seconds", 0)}
                if capture["scorable"]:
                    raw = read(out / f"{case}.response.json")["choices"][0]["message"]["content"]
                    try:
                        result["findings"] = parse_findings(raw, packet)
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
                                                        for row in rows.values())})


if __name__ == "__main__":
    main()
