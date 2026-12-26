"""Public brief preparation CLI."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys

from .contracts import digest, read, request_input, save, verify_snapshots
from .repair_budget import bind_budget, repair_settings, ticket_history, verify_budget
from .workflow import Stop, confirm_live, prepare, repair_prose


def main():
    home = Path.home()
    base = home / "ai/storyboard-rehearsal/writer"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "probe-web"])
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, default=base / "runtime/build/bin/llama-server")
    parser.add_argument("--weights", type=Path, default=base / "models/mistralai_Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf")
    parser.add_argument("--lease", type=Path, default=home / "ai/storyboard-build/v2/gpu.lock")
    parser.add_argument("--feedback", type=Path)
    parser.add_argument("--repair-handoff", type=Path)
    parser.add_argument("--rejection", type=Path)
    parser.add_argument("--prior-run", type=Path)
    parser.add_argument("--draft-from", type=Path, help="re-review an exact saved web draft and its snapshots")
    parser.add_argument("--research-from", type=Path, help="continue an interrupted web research assignment")
    parser.add_argument("--text", action="store_true", help="interpret the input file as caller notes")
    parser.add_argument("--web", action="store_true", help="use the staging DeepSeek public-web researcher")
    parser.add_argument("--tandem-root", type=Path,
                        default=home / "ai/autonomous-daily/researched-video/quality-30")
    args = parser.parse_args()
    if args.command == "probe-web":
        from .web import probe

        probe(str(args.input), args.out)
        return
    if args.repair_handoff and args.feedback:
        parser.error("supply either --repair-handoff or --feedback")
    if bool(args.rejection) != bool(args.prior_run) or (args.rejection and (
            not args.web or args.feedback or args.repair_handoff)):
        parser.error("a rejection requires --web and --prior-run, without legacy feedback or repair")
    if args.web and args.repair_handoff:
        parser.error("use --rejection for web repairs")
    if args.draft_from and (not args.web or args.text or args.rejection):
        parser.error("--draft-from requires the original JSON request and --web, without --rejection")
    if args.research_from and (not args.web or args.text or args.draft_from or args.rejection or args.feedback):
        parser.error("--research-from requires the original JSON request and --web, without draft or repair inputs")
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        terminal = args.out / "terminal.json"
        request_sha = digest(request_input(args.input, args.text))
        handoff = read(args.repair_handoff) if args.repair_handoff else None
        from .semantic import require_legacy_bundle, research_history, saved_draft, saved_research

        try:
            if args.draft_from:
                draft = saved_draft(args.draft_from, request_sha)
                feedback_sha = digest({"draft": draft, "inspection": read(args.feedback) if args.feedback else None})
            elif args.research_from:
                feedback_sha = digest(saved_research(args.research_from, request_sha))
            elif args.rejection:
                prior = read(args.prior_run / "bundle.json")
                history = research_history(args.prior_run, read(args.prior_run / "terminal.json"))
                feedback_sha = digest({"rejection": read(args.rejection), "prior": prior, **history})
            else:
                feedback_sha = digest(read(args.feedback)) if args.feedback else digest(handoff) if handoff else None
        except (ValueError, OSError, KeyError, IndexError, TypeError) as error:
            parser.error(f"cannot import the supplied checkpoint: {error}")
        args.feedback_sha256 = feedback_sha
        if terminal.exists():
            saved = read(terminal)
            if (saved["request_sha256"] != request_sha or saved.get("feedback_sha256") != feedback_sha
                    or saved.get("web", False) != args.web):
                parser.error("request changed; use a new run directory")
            if args.web:
                try:
                    if saved["status"] == "accepted":
                        bundle = read(args.out / "bundle.json")
                        if saved["bundle_sha256"] != digest(bundle):
                            parser.error("saved approval no longer matches the brief")
                        require_legacy_bundle(bundle)
                        verify_snapshots(bundle["evidence"], args.out / "retrieval")
                    if saved["status"] == "accepted" or "repair_budget" in saved:
                        research_history(args.out, saved)
                        verify_budget(repair_settings(args.out), saved)
                        if saved.get("review_profile") != (os.getenv("BRIEFGEN_REVIEW_PROFILE") or None):
                            parser.error("reviewer changed; use a new run directory")
                except (ValueError, OSError, KeyError) as error:
                    parser.error(str(error))
            if saved["status"] == "accepted" and not args.web:
                try:
                    confirm_live(Path(handoff["research_directory"]) if handoff else args.out)
                except Stop as error:
                    blocked = {"status": error.status, "reason": str(error), "request_sha256": request_sha}
                    save(args.out / "resume-withheld.json", blocked)
                    print((args.out / "resume-withheld.json").read_text(), end="")
                    return
            print(terminal.read_text(), end="")
            return
        web_config = {}
        try:
            if args.web:
                if args.prior_run:
                    require_legacy_bundle(read(args.prior_run / "bundle.json"))
                budget = bind_budget(args.out, source=args.prior_run or args.research_from or args.draft_from,
                                     returning=bool(args.prior_run))
                web_config = {"repair_budget": budget, "review_profile": os.getenv("BRIEFGEN_REVIEW_PROFILE") or None}
            bundle = repair_prose(args, handoff, request_sha) if handoff else prepare(args)
            if args.web:
                require_legacy_bundle(bundle)
            save(args.out / "bundle.json", bundle)
            result = {"status": "accepted", "bundle_sha256": digest(bundle)}
        except Stop as error:
            result = {"status": error.status, "reason": str(error)}
        except (OSError, RuntimeError, ValueError, KeyError, ArithmeticError, subprocess.SubprocessError) as error:
            status = "withheld"
            if args.web:
                status = "resource_limit_reached" if "exhausted its token budget" in str(error) or (
                    "exceeds the available context" in str(error)) else "infrastructure_error"
            result = {"status": status, "reason": str(error)}
        if web_config:
            web_config["repair_history"] = ticket_history(budget)
            web_config.update(research_history(args.out))
        save(terminal, {**result, **web_config, "request_sha256": request_sha, "feedback_sha256": feedback_sha,
                        **({"web": True} if args.web else {})})
        print(terminal.read_text(), end="")


if __name__ == "__main__":
    sys.exit(main())
