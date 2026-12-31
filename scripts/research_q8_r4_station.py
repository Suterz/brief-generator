"""Start or collect a named detached Stage A worker on the workstation."""
import argparse
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import time

from briefgen.contracts import read
from briefgen.runtime import process_identity
from scripts.research_q8_r4_continuation import seal


def worker_path(root, name):
    if not re.fullmatch(r"q8-1214-r4-repeat-[a-z0-9-]+", name):
        raise ValueError("expected a named R4 repeatability worker")
    return root / "reviewer-v8" / name


def supervise(root, worker, revision, panel, pin, *, educational=False):
    if read(worker / "reservation.json") != {"revision": revision, "panel": panel, "pin": pin}:
        raise ValueError("supervisor arguments differ from the launch reservation")
    mode = worker / "campaign.json"
    expected = {"mode": "educational"} if educational else None
    if (read(mode) if mode.exists() else None) != expected:
        raise ValueError("supervisor mode differs from the launch reservation")
    identity = process_identity(os.getpid())
    if identity is None:
        raise RuntimeError("cannot identify the detached supervisor")
    module = "research_q8_r4_educational" if educational else "research_q8_r4_repeatability"
    cmd = [sys.executable, "-B", "-u", "-m", f"scripts.{module}",
           "--root", str(root), "--out", str(worker / "panel"), "--panel", str(panel), "--pin", pin]
    start = time.time()
    seal(worker / "launch.json", {"pid": os.getpid(), "identity": identity, "cmd": cmd,
                                  "revision": revision, "started": start})
    code = 1
    try:
        seal(worker / "started.json", {"epoch": start, "cmd": cmd, "prior": "-"})
        code = subprocess.run(cmd, check=False).returncode
    finally:
        seal(worker / "exit.json", {"code": code, "ended": time.time()})
    return code


def wait(worker):
    """A disconnected observer can reattach without changing worker state."""
    exit_file = worker / "exit.json"
    if exit_file.is_file():
        return read(exit_file)
    launch = read(worker / "launch.json")
    try:
        fd = os.pidfd_open(launch["pid"])
    except ProcessLookupError:
        if not exit_file.is_file():
            raise RuntimeError("supervisor vanished without a terminal receipt") from None
    else:
        try:
            if process_identity(launch["pid"]) == launch["identity"]:
                select.select([fd], [], [])
        finally:
            os.close(fd)
    if not exit_file.is_file():
        raise RuntimeError("supervisor identity changed or exited without a terminal receipt")
    return read(exit_file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("start", "wait", "supervise"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--worker", required=True)
    parser.add_argument("--panel", type=int, choices=range(1, 8))
    parser.add_argument("--pin")
    parser.add_argument("--educational", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    root = args.root.resolve()
    worker = worker_path(root, args.worker)
    if args.mode == "wait":
        result = wait(worker)
        print(worker, result, flush=True)
        return 0 if result["code"] == 0 else 1
    if not args.panel or not re.fullmatch(r"[0-9a-f]{64}", args.pin or ""):
        parser.error("requires the exact registered panel and inventory pin")
    if args.educational and args.panel == 7:
        parser.error("the educational campaign only runs panels 1–6")
    repo = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True).strip():
        raise ValueError("workstation checkout is not clean")
    if args.mode == "supervise":
        return supervise(root, worker, revision, args.panel, args.pin, educational=args.educational)
    worker.mkdir()
    seal(worker / "reservation.json", {"revision": revision, "panel": args.panel, "pin": args.pin})
    if args.educational:
        seal(worker / "campaign.json", {"mode": "educational"})
    with (worker / "run.log").open("xb") as log:
        detached = subprocess.Popen(
            [sys.executable, "-B", "-u", "-m", __spec__.name, "supervise",
             "--root", str(root), "--worker", args.worker, "--panel", str(args.panel), "--pin", args.pin,
             *(["--educational"] if args.educational else [])],
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, cwd=repo, start_new_session=True,
        )
    print("launched", detached.pid, worker, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
