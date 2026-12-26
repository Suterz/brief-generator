"""Coordinate the brief and storyteller processes through the shared intake gate."""
from argparse import ArgumentParser
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from briefgen.contracts import digest, read, request_input, save
from briefgen.repair_budget import ENVIRONMENT_KEY, bind_budget, repair_limit, verify_budget
from briefgen.runtime import sha, tandem_context
from briefgen.semantic import research_history, saved_draft, saved_research


def process(command, path, env):
    if path.exists():
        prior = read(path)
        if prior["status"] != "infrastructure_error" or env.get("BRIEFGEN_RETRY_INFRASTRUCTURE") != "1":
            return prior
        version = 1
        archived = path.with_name(f"{path.stem}.infrastructure-{version:02}.json")
        while archived.exists():
            version += 1
            archived = path.with_name(f"{path.stem}.infrastructure-{version:02}.json")
        path.rename(archived)
    with subprocess.Popen([sys.executable, "-B", *map(str, command)], env=env, start_new_session=True) as worker:
        try:
            status = worker.wait()
        except BaseException:
            try:
                os.killpg(worker.pid, signal.SIGTERM)
                worker.wait(timeout=18)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(worker.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            except ProcessLookupError:
                pass
            raise
    if status in {-signal.SIGTERM, -signal.SIGINT, 128 + signal.SIGTERM}:
        return {"status": "interrupted", "reason": "stage cancelled", "resumable": True}
    if status or not path.is_file():
        return {"status": "infrastructure_error", "reason": f"missing terminal receipt (exit {status})"}
    return read(path)


def main():
    parser = ArgumentParser(description=__doc__)
    for word in ("input", "out", "lab"):
        parser.add_argument(word, type=Path)
    parser.add_argument("--text", action="store_true")
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    def interrupted(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, interrupted)
    with (out / ".job-lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            run(args)
        except (KeyboardInterrupt, SystemExit) as error:
            if isinstance(error, KeyboardInterrupt) or error.code == 128 + signal.SIGTERM:
                result = {"status": "interrupted", "reason": "worker cancelled", "resumable": True}
                save(out / f"interruption-{time.time_ns()}.json", result)
                if not (out / "job-outcome.json").exists():
                    save(out / "job-outcome.json", result)
            raise


def candidate_configuration(lab):
    repo = Path(__file__).resolve().parents[1]
    if subprocess.check_output(["git", "-C", repo, "status", "--porcelain"], text=True).strip():
        raise SystemExit(f"staging requires a clean checkout: {repo}")
    config = {"repair_limit": repair_limit(),
              "review_profile": os.getenv("BRIEFGEN_REVIEW_PROFILE") or None,
              "context_tokens": tandem_context(),
              "brief_model_manifest_sha256": sha(lab / "models/deepseek/pinned-files.json"),
              "brief_runtime_sha256": sha(lab / "runtime/tandem/bin/llama-server"),
              "intake_model": "DeepSeek V4.1 Flash/tandem",
              "intake_skill_sha256": sha(repo / "skills/synthesize/story-intake.md"),
              "provider": "brave" if os.getenv("BRAVE_SEARCH_API_KEY") else "duckduckgo-lite"}
    config["brief_commit"] = subprocess.check_output(
        ["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    return config


def run(args):
    out = args.out
    request_hash = digest(request_input(args.input, args.text))
    candidate = candidate_configuration(args.lab)
    config = {"request_sha256": request_hash, "request_file_sha256": sha(args.input), "candidate": candidate}
    draft_source = None
    research_source = None
    inspection = None
    if draft_root := os.getenv("BRIEFGEN_REUSE_DRAFTS"):
        prior = Path(draft_root) / args.input.stem
        if any(prior.glob("content-brief-*.json")) and any(prior.glob("evidence-*.json")):
            draft_source = prior.resolve()
            config["draft_source"] = str(draft_source)
            config["draft_checkpoint_sha256"] = digest(saved_draft(draft_source, request_hash))
            if inspection_root := os.getenv("BRIEFGEN_INDEPENDENT_INSPECTIONS"):
                candidate_note = Path(inspection_root) / f"{args.input.stem}.json"
                if candidate_note.is_file():
                    inspection = candidate_note.resolve()
                    config["inspection_file_sha256"] = sha(inspection)
    if not draft_source and (research_root := os.getenv("BRIEFGEN_RESEARCH_CHECKPOINTS")):
        prior = (Path(research_root) / args.input.stem).resolve()
        if prior.is_dir():
            research_source = prior
            config["research_source"] = str(prior)
            config["research_checkpoint_sha256"] = digest(saved_research(prior, request_hash))
    settings = bind_budget(out, source=draft_source or research_source)
    config["repair_budget"] = settings
    budget = settings["limit"]
    pin = out / "job-configuration.json"
    if pin.exists() and read(pin) != config:
        raise SystemExit("staged job configuration changed; use a new run directory")
    save(pin, config)
    elapsed = out / "elapsed.json"
    initial = read(elapsed)["seconds"] if elapsed.exists() else 0
    started = time.monotonic()
    env = {**os.environ, ENVIRONMENT_KEY: settings["ledger"]}
    base = ["-m", "briefgen", "prepare", args.input, "--web", "--tandem-root", args.lab]
    if args.text:
        base += ["--text"]
    stages = []
    seen = set()
    previous = None
    for index in range(budget + 2):
        stage = out if not index else out / f"handoff-{index:02}"
        command = [*base, "--out", stage]
        if previous:
            command += ["--prior-run", previous, "--rejection", previous / "intake/intake-outcome.json"]
        elif draft_source:
            command += ["--draft-from", draft_source]
            if inspection:
                command += ["--feedback", inspection]
        elif research_source:
            command += ["--research-from", research_source]
        terminal = process(command, stage / "terminal.json", env)
        stages.append({"stage": str(stage), "brief": terminal})
        if terminal["status"] != "accepted":
            result = terminal
            break
        verify_budget(settings, terminal)
        research_history(stage, terminal)
        bundle = stage / "bundle.json"
        if (not bundle.is_file() or digest(read(bundle)) != terminal["bundle_sha256"]
                or terminal["request_sha256"] != request_hash):
            result = {"status": "infrastructure_error", "reason": "brief receipt does not bind bundle and request"}
            break
        intake_dir = stage / "intake"
        intake = process(["-m", "briefgen.story_intake", bundle,
                          "--tandem-root", args.lab, "--out", intake_dir],
                          intake_dir / "intake-outcome.json", env)
        stages[-1]["intake"] = intake
        if (intake["status"] in {"accepted", "brief_repair_required"}
                and intake.get("bundle_sha256") != terminal["bundle_sha256"]):
            result = {"status": "infrastructure_error", "reason": "storyteller receipt does not bind bundle"}
            break
        if intake["status"] != "brief_repair_required":
            result = intake
            break
        key = (intake["bundle_sha256"], digest(intake["findings"]))
        if key in seen:
            result = {"status": "repeated_failure_without_progress", "reason": "identical intake objection and bundle"}
            break
        seen.add(key)
        previous = stage
    else:
        result = {"status": "resource_limit_reached", "reason": "handoff stage limit"}
    seconds = round(initial + time.monotonic() - started, 2)
    save(elapsed, {"seconds": seconds})
    outcome = {**result, "final_stage": str(stage), "stages": stages, "elapsed_seconds": seconds,
               "brief_model_calls": sum(len(list(Path(s["stage"]).glob("*.response.json"))) for s in stages),
               "intake_model_calls": sum(len(list((Path(s["stage"]) / "intake").glob("*.response.json"))) for s in stages)}
    save(out / "job-outcome.json", outcome)
    print(json.dumps(outcome, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
