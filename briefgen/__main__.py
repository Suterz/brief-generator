"""Public brief preparation CLI."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys

from .contracts import digest, read, request_input, save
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
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        terminal = args.out / "terminal.json"
        request_sha = digest(request_input(args.input, args.text))
        handoff = read(args.repair_handoff) if args.repair_handoff else None
        feedback_sha = digest(read(args.feedback)) if args.feedback else digest(handoff) if handoff else None
        if terminal.exists():
            saved = read(terminal)
            if (saved["request_sha256"] != request_sha or saved.get("feedback_sha256") != feedback_sha
                    or saved.get("web", False) != args.web):
                parser.error("request changed; use a new run directory")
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
        try:
            bundle = repair_prose(args, handoff, request_sha) if handoff else prepare(args)
            save(args.out / "bundle.json", bundle)
            result = {"status": "accepted", "bundle_sha256": digest(bundle)}
        except Stop as error:
            result = {"status": error.status, "reason": str(error)}
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            result = {"status": "withheld", "reason": str(error)}
        save(terminal, {**result, "request_sha256": request_sha, "feedback_sha256": feedback_sha,
                        **({"web": True} if args.web else {})})
        print(terminal.read_text(), end="")


if __name__ == "__main__":
    sys.exit(main())
