"""Public brief preparation CLI."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys

from .contracts import digest, read, save
from .workflow import Stop, prepare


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
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        terminal = args.out / "terminal.json"
        request_sha = digest(read(args.input))
        if terminal.exists():
            if read(terminal)["request_sha256"] != request_sha:
                parser.error("request changed; use a new run directory")
            print(terminal.read_text(), end="")
            return
        try:
            bundle = prepare(args)
            save(args.out / "bundle.json", bundle)
            result = {"status": "accepted", "bundle_sha256": digest(bundle)}
        except Stop as error:
            result = {"status": error.status, "reason": str(error)}
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            result = {"status": "withheld", "reason": str(error)}
        save(terminal, {**result, "request_sha256": request_sha})
        print(terminal.read_text(), end="")


if __name__ == "__main__":
    sys.exit(main())
