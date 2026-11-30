"""Public brief preparation CLI."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys

from .contracts import digest, read, request_input, save
from .workflow import Stop, confirm_live, prepare


def main():
    home = Path.home()
    base = home / "ai/storyboard-rehearsal/writer"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare"])
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, default=base / "runtime/build/bin/llama-server")
    parser.add_argument("--weights", type=Path, default=base / "models/mistralai_Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf")
    parser.add_argument("--lease", type=Path, default=home / "ai/storyboard-build/v2/gpu.lock")
    parser.add_argument("--feedback", type=Path)
    parser.add_argument("--stop-after", choices=["evaluate"],
                        help="run the public request evaluator without preparing a brief")
    parser.add_argument("--text", action="store_true", help="interpret the input file as caller notes")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        terminal = args.out / ("intake-terminal.json" if args.stop_after else "terminal.json")
        request_sha = digest(request_input(args.input, args.text))
        feedback_sha = digest(read(args.feedback)) if args.feedback else None
        if terminal.exists():
            saved = read(terminal)
            if saved["request_sha256"] != request_sha or saved.get("feedback_sha256") != feedback_sha:
                parser.error("request changed; use a new run directory")
            if saved["status"] == "accepted" and not args.stop_after:
                try:
                    confirm_live(args.out)
                except Stop as error:
                    blocked = {"status": error.status, "reason": str(error), "request_sha256": request_sha}
                    save(args.out / "resume-withheld.json", blocked)
                    print((args.out / "resume-withheld.json").read_text(), end="")
                    return
            print(terminal.read_text(), end="")
            return
        try:
            output = prepare(args)
            if args.stop_after:
                result = {"status": "accepted", **output}
            else:
                save(args.out / "bundle.json", output)
                result = {"status": "accepted", "bundle_sha256": digest(output)}
        except Stop as error:
            result = {"status": error.status, "reason": str(error)}
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            result = {"status": "withheld", "reason": str(error)}
        save(terminal, {**result, "request_sha256": request_sha, "feedback_sha256": feedback_sha})
        print(terminal.read_text(), end="")


if __name__ == "__main__":
    sys.exit(main())
