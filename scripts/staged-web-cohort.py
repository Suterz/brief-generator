"""Run the frozen cohort after the three independently reviewed live briefs."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def read(path):
    return json.loads(path.read_bytes())


def hash_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def save(path, data):
    pending = path.with_suffix(".pending")
    pending.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    pending.replace(path)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("freeze", type=Path)
    parser.add_argument("gate", type=Path, help="independently audited three-case qualification in JSON")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    root = args.freeze.resolve().parent
    here = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(here))
    from staged_web_job import candidate_configuration

    story = Path(os.environ.get("BRIEFGEN_STORY_REPO", root / "story-brief-web")).resolve()
    candidate = candidate_configuration(root, story)
    request_rows = read(args.freeze)["requests"]
    requests = {}
    for row in request_rows:
        path = root / row["request"]
        if hash_file(path) != row["request_file_sha256"]:
            raise SystemExit(f"frozen request changed: {path}")
        requests[row["topic"]] = path
    if len(requests) != 30:
        raise SystemExit("expected exactly 30 frozen requests")
    gate = read(args.gate)
    if set(gate) != {"19", "20", "25"}:
        raise SystemExit("chess, ShareAlike and wind-barb cases must qualify first")
    for topic, row in gate.items():
        run = Path(row["run"])
        job = read(run / "job-outcome.json")
        final = Path(job["final_stage"])
        intake = read(final / "intake/intake-outcome.json")
        terminal = read(final / "terminal.json")
        qualified = read(run / "job-configuration.json")
        if (not row["independently_correct"] or not row["unseeded_live"] or
                qualified["candidate"] != candidate or
                qualified["request_file_sha256"] != hash_file(requests[topic]) or
                job["status"] != "accepted" or intake["status"] != "accepted" or
                intake["bundle_sha256"] != terminal["bundle_sha256"] or
                hash_file(final / "bundle.json") != row["bundle_sha256"] or
                read(final / "bundle.json")["request"] != read(requests[topic])):
            raise SystemExit(f"qualification not established for {topic}")
    pin = {"freeze_sha256": hash_file(args.freeze), "candidate": candidate,
           "approval_sha256": hash_file(args.gate)}
    args.out.mkdir(parents=True, exist_ok=True)
    pin_file = args.out / "configuration.json"
    if pin_file.exists() and read(pin_file) != pin:
        raise SystemExit("cohort configuration changed; use a new output directory")
    save(pin_file, pin)
    register = args.out / "register.json"
    rows = read(register) if register.exists() else {}
    env = {**os.environ, "BRIEFGEN_STORY_REPO": str(story), "BRIEFGEN_TANDEM_ROOT": str(root)}
    for topic, request in requests.items():
        prior = rows.get(topic, {})
        if prior.get("job", {}).get("status") and prior["job"]["status"] != "infrastructure_error":
            continue
        run = args.out / topic
        run.mkdir(exist_ok=True)
        started = time.monotonic()
        with (run / "launcher.log").open("ab") as log:
            process = subprocess.run(["bash", here / "scripts/staged-web-brief.sh", request, run],
                                     stdout=log, stderr=subprocess.STDOUT, env=env, check=False)
        terminal, intake, job = run / "terminal.json", run / "intake/intake-outcome.json", run / "job-outcome.json"
        outcome = read(job) if job.exists() else {"status": "infrastructure_error", "reason": "missing job receipt"}
        rows[topic] = {
            "process_exit": process.returncode,
            "elapsed_seconds": outcome.get("elapsed_seconds", round(time.monotonic() - started, 2)),
            "brief_model_calls": outcome.get("brief_model_calls"),
            "intake_model_calls": outcome.get("intake_model_calls"),
            "brief": read(terminal) if terminal.exists() else {"status": "missing_terminal"},
            "intake": read(intake) if intake.exists() else {"status": "not_run"},
            "job": outcome,
            "independent_correctness": "pending",
        }
        save(register, rows)
        print(topic, rows[topic]["job"]["status"], flush=True)


if __name__ == "__main__":
    main()
