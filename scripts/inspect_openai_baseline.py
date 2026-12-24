"""Extract Astra answers and operational metrics; semantic grading stays independent."""
import argparse
from pathlib import Path
import re

from briefgen.contracts import digest, read, save
from briefgen.educational_quality import active_ref
from scripts.research_openai_r1 import final_text


HEADLINE = re.compile(
    r"^\s*(?:\*\*)?(ACCEPT|MATERIAL CORRECTION|CITATION REPAIR|WITHHOLD)\b", re.IGNORECASE
)


def inspect(panel):
    key = read(panel / "grading-key.json")
    if not all(map(active_ref, key.values())):
        raise ValueError("archival panel is outside active evaluation")
    requests = read(panel / "requests.json")
    summary = read(panel / "summary.json")
    captures = summary["captures"]
    if set(requests) != set(captures) or not set(key) <= set(requests):
        raise ValueError("response inventory differs from the frozen panel")
    reviews, critiques = {}, {}
    for case, capture in captures.items():
        path = panel / f"{case}.response.json"
        raw = read(path) if path.is_file() else None
        text = final_text(raw) if raw is not None else ""
        entry = {**capture, "request_sha256": digest(requests[case]),
                 "response_sha256": digest(raw) if raw is not None else None,
                 "final": text}
        if case in key:
            match = HEADLINE.match(text) if capture["scorable"] else None
            entry["reported_disposition"] = match[1].lower().replace(" ", "_") if match else None
            reviews[case] = entry
        else:
            critiques[case] = entry
    return {"reviews": reviews, "answer_informed_diagnostics": critiques,
            "reservation": read(panel / "reservation.json"),
            "cost_microusd": {name: summary[name] for name in
                              ("generation_microusd", "unreconciled_microusd")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    save(args.out, inspect(args.panel))


if __name__ == "__main__":
    main()
