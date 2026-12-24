"""Judge layout-tolerant parsing separately from the original Q8 transfer."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_benchmark_scope import check_active_key, check_active_request
from scripts.research_local_task_transfer import final_text, task_row
from scripts.research_task_architecture import joined


def normalize(source, reference, out):
    hdir, cdir = source / "history", source / "compact"
    for folder in (hdir, cdir):
        check_active_key(read(folder / "grading-key.json"))
    history, compact = (read(folder / "requests.json") for folder in (hdir, cdir))
    for batch in (history, compact):
        for request in batch.values():
            check_active_request(request["input"])
    out.mkdir(parents=True, exist_ok=False)
    tasks = {}
    for label, request in history.items():
        case, role = label.rsplit(".", 1)
        status = read(hdir / f"{label}.verification.json")
        text = final_text(hdir, label) if status["scorable"] else ""
        packet = json.loads(request["input"][1]["content"])
        tasks.setdefault(case, {})[role] = task_row(role, status, text, packet, presentation=True)
    save(out / "history.json", {case: joined(rows) for case, rows in tasks.items()})
    tasks = {}
    for label, request in compact.items():
        status = read(cdir / f"{label}.verification.json")
        order = reference[label]["cases"]
        role = reference[label]["role"]
        values = {case: [] for case in order}
        if status["scorable"]:
            for line in final_text(cdir, label).splitlines():
                if line.strip():
                    case, entry = line.split("|", 1)
                    values[case].append(entry)
        for index, case in enumerate(order):
            if request["input"][2 * index + 1]["content"] != f"Case ID: {case}":
                raise ValueError("archived packet order differs")
            packet = json.loads(request["input"][2 * index + 2]["content"])
            tasks.setdefault(case, {})[role] = task_row(role, status, "\n".join(values[case]), packet,
                                                        anchored=role == "explanations", presentation=True)
    save(out / "compact.json", {case: joined(rows) for case, rows in tasks.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "assignment", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    normalize(args.source, read(args.assignment), args.out)


if __name__ == "__main__":
    main()
