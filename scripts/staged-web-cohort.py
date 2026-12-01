"""Run the frozen cohort serially and retain its first outcomes."""
from argparse import ArgumentParser
import fcntl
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
    parser.add_argument("out", type=Path)
    parser.add_argument("--adopt", type=Path, help="same-pin run root with existing job receipts")
    parser.add_argument("--retry-infrastructure", action="store_true")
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
    pin = {"freeze_sha256": hash_file(args.freeze), "candidate": candidate}
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".cohort-lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_cohort(args, pin, requests, here, story, root)


def run_cohort(args, pin, requests, here, story, root):
    pin_file = args.out / "configuration.json"
    if pin_file.exists() and read(pin_file) != pin:
        raise SystemExit("cohort configuration changed; use a new output directory")
    save(pin_file, pin)
    register = args.out / "register.json"
    rows = read(register) if register.exists() else {}
    env = {**os.environ, "BRIEFGEN_STORY_REPO": str(story), "BRIEFGEN_TANDEM_ROOT": str(root)}
    if args.retry_infrastructure:
        env["BRIEFGEN_RETRY_INFRASTRUCTURE"] = "1"
    for topic, request in requests.items():
        prior = rows.get(topic, {})
        status = prior.get("job", {}).get("status")
        if status and status != "interrupted" and (status != "infrastructure_error" or not args.retry_infrastructure):
            continue
        run = args.out / topic
        if args.adopt and not run.exists():
            existing = (args.adopt / topic).resolve()
            configuration = existing / "job-configuration.json"
            job = existing / "job-outcome.json"
            if job.is_file() and configuration.is_file():
                saved = read(configuration)
                if (saved["candidate"] == pin["candidate"] and
                        saved["request_file_sha256"] == hash_file(request) and
                        read(job)["status"] not in {"infrastructure_error", "interrupted"}):
                    run.symlink_to(existing, target_is_directory=True)
        run.mkdir(exist_ok=True)
        started = time.monotonic()
        terminal, intake, job = run / "terminal.json", run / "intake/intake-outcome.json", run / "job-outcome.json"
        exit_code = 0
        saved_status = read(job)["status"] if job.is_file() else None
        if saved_status in {None, "interrupted"} or (args.retry_infrastructure and saved_status == "infrastructure_error"):
            with (run / "launcher.log").open("ab") as log:
                process = subprocess.run(["bash", here / "scripts/staged-web-brief.sh", request, run],
                                         stdout=log, stderr=subprocess.STDOUT, env=env, check=False)
                exit_code = process.returncode
        outcome = read(job) if job.exists() else {"status": "infrastructure_error", "reason": "missing job receipt"}
        rows[topic] = {
            "process_exit": exit_code,
            "elapsed_seconds": outcome.get("elapsed_seconds", round(time.monotonic() - started, 2)),
            "brief_model_calls": outcome.get("brief_model_calls"),
            "intake_model_calls": outcome.get("intake_model_calls"),
            "brief": read(terminal) if terminal.exists() else {"status": "missing_terminal"},
            "intake": read(intake) if intake.exists() else {"status": "not_run"},
            "job": outcome,
            "first_job": prior.get("first_job", prior.get("job", outcome)),
            "independent_correctness": prior.get("independent_correctness", "pending"),
        }
        save(register, rows)
        print(topic, rows[topic]["job"]["status"], flush=True)


if __name__ == "__main__":
    main()
