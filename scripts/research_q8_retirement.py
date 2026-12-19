"""Retire only the archived 1017 Q8 files after two independently reproduced 1214 passes."""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import os
from pathlib import Path
import shutil
import signal
import stat
import time

from briefgen.contracts import digest, read
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import DIRECTORY, FILES, installed, snapshot
from scripts.research_q8_comparison import write
from scripts.research_q8_installation import check_inventory
from scripts.research_q8_qualification import previous_stages
from scripts.research_q8_recovery import DEDICATED, DEDICATED_BYTES, RECOVERY, postboot, recovery, workstation
from scripts.research_q8_selection import station_tokenizer, upstream


def evidence(archive, folder, selection, tokenizer, passes):
    """Rebuild on each host. The local copy must cover the same raw files, grades and successful repeats."""
    if len(passes) != 2 or passes[0] == passes[1]:
        raise ValueError("two distinct four-case passes required")
    earlier, studies = previous_stages(archive, selection, tokenizer, passes)
    if list(studies) != ["first", "repeat"] or [r["run"] for r in earlier] != list(passes):
        raise ValueError("missing complete four-case passes")
    return {"selection_sha256": digest(selection), "passes": earlier, "recovery": recovery(archive, folder),
            "postboot": postboot(archive, folder, tokenizer),
            "studies": {stage: digest(study) for stage, study in studies.items()}}


@contextmanager
def workspace_locks(paths):
    """Acquire the same existing leases, in the same order as the reviewer. Never queue a removal."""
    with ExitStack() as resources:
        for path in paths:
            if path.resolve() != path or not path.is_file():
                raise ValueError("missing or aliased workstation lock")
            stream = resources.enter_context(path.open("rb"))
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def verify_content(models, stamps, pins):
    """Hash every original, dedicated and replacement file. A mismatched retained file also blocks release."""
    if stamps.keys() != pins.keys() or len({(v["st_dev"], v["st_ino"]) for v in stamps.values()}) != len(stamps):
        raise ValueError("unexpected or shared model file")
    rows = {}
    for name, stamp in stamps.items():
        path = models / name
        start = time.monotonic()
        if (path.resolve() != path or not path.is_relative_to(models) or snapshot(path) != stamp
                or sha(path) != pins[name] or snapshot(path) != stamp):
            raise ValueError(f"size, identity or SHA-256 mismatch: {name}")
        rows[name] = {"stamp": stamp, "sha256": pins[name], "seconds": round(time.monotonic() - start, 3)}
        print("verified", name, stamp["st_size"], pins[name], rows[name]["seconds"], flush=True)
    return rows


@contextmanager
def exclusive_files(models, rows):
    """Linux write leases on read-only descriptors reject existing readers and mappings across all users."""
    broken = False

    def interrupt(*_):
        nonlocal broken
        broken = True

    with ExitStack() as resources:
        previous = signal.signal(signal.SIGIO, interrupt)
        resources.callback(signal.signal, signal.SIGIO, previous)
        handles = {}
        for name in rows:
            fd = os.open(models / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            resources.callback(os.close, fd)
            fcntl.fcntl(fd, fcntl.F_SETLEASE, fcntl.F_WRLCK)
            handles[name] = fd

        def check(name):
            fd = handles[name]
            info = os.fstat(fd)
            stamp = rows[name]["stamp"]
            if (broken or fcntl.fcntl(fd, fcntl.F_GETLEASE) != fcntl.F_WRLCK
                    or info.st_nlink != 1 or not stat.S_ISREG(info.st_mode)
                    or any(getattr(info, k) != v for k, v in stamp.items()) or snapshot(models / name) != stamp):
                raise ValueError(f"lease lost or model file changed: {name}")
            return fd

        for name in rows:
            check(name)
        yield check


def model_files(root, folder):
    models = root / "models"
    identity = workstation(root, folder, probe=True)
    installed(models / DIRECTORY)
    receipt, _ = check_inventory(models / DIRECTORY)
    inventory = read(folder / "static/inventory.json")
    original = read(folder / "static/iq2/pinned-files.json")
    stamps, pins = {}, {}
    for directory, physical, expected in (
            ("deepseek", identity["original"], {r["path"]: r["lfs"]["oid"] for r in original["files"]}),
            (DIRECTORY, receipt["snapshots"], {Path(r["path"]).name: r["lfs"]["oid"] for r in FILES}),
            (DEDICATED, identity["dedicated"], {r["file"]: r["sha256"] for r in inventory["dedicated"]})):
        if physical.keys() != expected.keys() or any(Path(k).name != k for k in expected):
            raise ValueError("weight paths differ from recovery and publication pins")
        for name, pin in expected.items():
            key = f"{directory}/{name}"
            stamps[key], pins[key] = physical[name], pin
    if len(pins) != 24 or len(identity["dedicated"]) != 9:
        raise ValueError("need all 24 distinct model files")
    return identity, verify_content(models, stamps, pins)


def release(models, rows, names, out, proof, *, retire):
    """Keep the verified descriptors open until all nine links are removed. No directory removal or glob deletion."""
    directory = models / DEDICATED
    targets = [f"{DEDICATED}/{name}" for name in names]
    if (len(set(targets)) != 9 or len(targets) != 9 or any(Path(n).name != n or not n.endswith(".gguf") for n in names)
            or set(targets) != {k for k in rows if Path(k).parent == Path(DEDICATED)}
            or sum(rows[k]["stamp"]["st_size"] for k in targets) != DEDICATED_BYTES
            or directory.resolve() != directory or directory.stat().st_uid != os.getuid()
            or directory.stat().st_mode & 0o077):
        raise ValueError("unexpected 1017 retirement scope or permissions")
    before = shutil.disk_usage(models).free
    removed = []
    with exclusive_files(models, rows) as check, ExitStack() as resources:
        parent = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
        resources.callback(os.close, parent)
        write(out / "verified.json", {"proof_sha256": digest(proof), "files": rows, "exclusive": list(rows),
                                      "targets": targets, "retire": retire, "free_before": before})
        if retire:
            for name, key in zip(names, targets, strict=True):
                fd = check(key)
                if not os.path.samestat(os.fstat(fd), os.stat(name, dir_fd=parent, follow_symlinks=False)):
                    raise ValueError("dedicated filename changed during retirement")
                os.unlink(name, dir_fd=parent)
                if os.fstat(fd).st_nlink != 0:
                    raise ValueError("unexpected remaining link to a dedicated file")
                removed.append(key)
                print("removed", key, flush=True)
            os.fsync(parent)
        for name in rows.keys() - set(removed):
            check(name)
    after = shutil.disk_usage(models).free
    return {"removed": removed, "removed_bytes": sum(rows[k]["stamp"]["st_size"] for k in removed),
            "free_before": before, "free_after": after, "free_delta": after - before}


def run(root, out, local_copy, selection, passes, *, retire):
    if (root != Path.home() / "ai/autonomous-daily/researched-video/quality-30" or root.resolve() != root
            or out.resolve() != out or out.parent.parent != root / "reviewer-v8" or out.name != "panel"
            or not out.parent.name.startswith("q8-retire-1017-")):
        raise ValueError("use the dedicated research workstation and a fresh 1017 retirement record")
    start = time.time()
    archive = root / "reviewer-v8"
    folder = archive / RECOVERY
    models = root / "models"
    out.mkdir()
    locks = [archive / "qualification-worker.lock", Path.home() / "ai/storyboard-build/v2/gpu.lock"]
    with workspace_locks(locks):
        proof = evidence(archive, folder, selection, station_tokenizer(archive), passes)
        if proof != read(local_copy):
            raise ValueError("workstation and analysis-host recovery or qualification evidence differ")
        write(out / "evidence.json", proof)
        identity, rows = model_files(root, folder)
        write(out / "publication.json", identity["publication"])
        result = release(models, rows, list(identity["dedicated"]), out, proof, retire=retire)
        installed(models / DIRECTORY)
        check_inventory(models / DIRECTORY)
        alias = read(folder / "static/inventory.json")["retained_iq2"]
        if ((models / "deepseek" / alias["alias"]).readlink() != Path(alias["shared_target"])
                or any(snapshot(models / n) != rows[n]["stamp"] for n in rows.keys() - set(result["removed"]))
                or any(os.path.lexists(models / n) for n in result["removed"])):
            raise ValueError("unexpected post-retirement installation")
        result.update(verified_sha256=sha(out / "verified.json"), elapsed_seconds=round(time.time() - start, 3),
                      retained=sorted(rows.keys() - set(result["removed"])), api_usd=0)
        write(out / "finished.json", result)
        print("Removed bytes", result["removed_bytes"], "retained files", len(result["retained"]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path, help="produce independent analysis-host evidence")
    source.add_argument("--root", type=Path, help="check the research workstation with both leases")
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--selection", type=Path, required=True)
    cli.add_argument("--passes", nargs=2, required=True, metavar=("FIRST", "REPEAT"))
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--local-copy", type=Path, help="analysis-host evidence, required on the workstation")
    cli.add_argument("--retire", action="store_true", help="unlink the nine verified dedicated weights after every check")
    args = cli.parse_args()
    os.umask(0o077)
    if args.archive:
        if args.retire or args.local_copy or not args.tokenizer:
            cli.error("analysis requires --tokenizer and cannot remove weights")
        proof = evidence(args.archive, args.archive / ("q8-" + RECOVERY), read(args.selection),
                         upstream(args.tokenizer), args.passes)
        write(args.out, proof)
        print("Verified recovery and qualification", digest(proof))
    elif not args.local_copy or args.tokenizer:
        cli.error("the workstation needs the independently verified --local-copy and its own pinned tokenizer")
    else:
        run(args.root, args.out, args.local_copy, read(args.selection), args.passes, retire=args.retire)


if __name__ == "__main__":
    main()
