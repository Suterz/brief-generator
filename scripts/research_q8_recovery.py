"""Read-only verification of the two 1017 recovery copies. This command never removes weights."""
import argparse
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen

from briefgen.contracts import digest, read
from briefgen.runtime import sha
from scripts import fetch_deepseek_q8_backbone as backbone
from scripts.fetch_deepseek_1214 import snapshot
from scripts.research_q8_comparison import POSTBOOT, inspect, write
from scripts.research_q8_selection import graded, station_tokenizer, upstream


RECOVERY = "1017-recovery-dfcee0e"
DEDICATED = "deepseek-q8-dfcee0e"
DEDICATED_BYTES = 416_214_021_421
PINS = {"static-sha256.json": "e597b098cbed5890c55df3433ae2d1a39861cf1286cbb2540ed6d90f91214857",
        "earlier-local-receipts-sha256.json": "09925208a01a866f33fd5a0b4d495994ef6a195bc448a9141a67cdfbff415a22",
        "RECOVERY.md": "4ad346e6c187e3961e40da1b15d6295112ca8242331c05c43c6803064ebfcfe9"}


def verify_files(directory, index, *, fallback=None):
    for name, pin in index.items():
        base = fallback if fallback and not (directory / name).exists() else directory
        path = base / name
        if (Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink()
                or not path.resolve().is_relative_to(base.resolve()) or not path.is_file() or sha(path) != pin):
            raise ValueError(f"missing or changed recovery file: {name}")


def recovery(archive, folder):
    verify_files(folder, PINS)
    earlier = read(folder / "earlier-local-receipts-sha256.json")
    static = read(folder / "static-sha256.json")
    verify_files(folder / "static", static)
    verify_files(archive, earlier, fallback=folder / "local-replays")
    inventory = read(folder / "static/inventory.json")
    verify_files(folder / "derived-runtime", inventory["runtime_source_files"])
    return {"pins": PINS, "earlier_files": len(earlier), "static_files": len(static),
            "derived_sources": inventory["runtime_source_files"], "inventory_sha256": digest(inventory)}


def postboot(archive, folder, tokenizer):
    study = inspect(archive, POSTBOOT, tokenizer)
    scores = graded(archive, POSTBOOT, study)
    panel = archive / POSTBOOT / "panel"
    for path in (folder / "static/postboot").iterdir():
        if sha(panel / path.name) != sha(path):
            raise ValueError("the original 1017 runtime control changed")
    index = {}
    for directory in (archive / POSTBOOT, archive / "reports-1214" / POSTBOOT):
        for path in directory.rglob("*"):
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise ValueError(f"unexpected receipt path: {path}")
            if path.is_file():
                index[path.relative_to(archive).as_posix()] = sha(path)
    return {"study_sha256": digest(study), "scores_sha256": digest(scores), "files": index}


def stamp(row):
    return {"st_dev": row["device"], "st_ino": row["inode"], "st_size": row["size"],
            "st_mtime_ns": row["mtime_ns"], "st_ctime_ns": row["ctime_ns"]}


def identities(q8, iq2, dedicated, retained, alias, target):
    """The original lookup and the Q8 copy must be separate files; keep the original split alias intact."""
    if q8.is_symlink() or iq2.is_symlink() or q8.resolve() == iq2.resolve():
        raise ValueError("ambiguous model directories")
    if not (iq2 / alias).is_symlink() or (iq2 / alias).readlink() != Path(target) or target not in retained:
        raise ValueError("original IQ2 Engram alias changed")
    if ({f.name for f in q8.glob("*.gguf")} != dedicated.keys()
            or {f.name for f in iq2.glob("*.gguf")} != retained.keys() | {alias}):
        raise ValueError("unexpected 1017 weight inventory")
    current = {name: snapshot(q8 / name) for name in dedicated}
    original = {name: snapshot(iq2 / name) for name in retained}
    if (current != dedicated or {name: row["st_size"] for name, row in original.items()} != retained
            or len({(s["st_dev"], s["st_ino"]) for s in [*current.values(), *original.values()]})
            != len(current) + len(original)):
        raise ValueError("changed or shared 1017 file identity")
    return {"dedicated": current, "original": original}


def publication(q8, saved):
    """Check actual bounded retrieval of every pinned backbone file against its local GGUF header."""
    manifest = backbone.manifest()
    if manifest != saved:
        raise ValueError("published 1017 recovery manifest changed")
    headers = {}
    for item in manifest["files"]:
        url = f"https://huggingface.co/{backbone.REPO}/resolve/{backbone.REVISION}/{item['path']}"
        request = Request(url, headers={"Range": "bytes=0-127", "Accept-Encoding": "identity"})
        path = q8 / Path(item["path"]).name
        with urlopen(request, timeout=45) as response, path.open("rb") as stream:
            if response.status != 206 or response.headers.get("Content-Range") != f"bytes 0-127/{item['size']}":
                raise ValueError("unverified recovery range")
            data = response.read(129)
            if len(data) != 128 or data[:4] != b"GGUF" or data != stream.read(128):
                raise ValueError(f"published header differs for {path.name}")
            headers[path.name] = sha256(data).hexdigest()
    return {"manifest_sha256": digest(manifest), "header_sha256": headers}


def workstation(root, folder, *, probe=False):
    static = folder / "static"
    inventory = read(static / "inventory.json")
    q8 = root / "models" / DEDICATED
    iq2 = root / "models/deepseek"
    shared = inventory["retained_iq2"]
    for directory, source, names in (
            (q8, "q8", ("assembly.json", "backbone-pin.json", "backbone-verified.json", "original-iq2-template.jinja")),
            (iq2, "iq2", ("pinned-files.json",))):
        verify_files(directory, {name: sha(static / source / name) for name in names})
    verify_files(root / "runtime", inventory["runtime_source_files"])
    assembly, original = read(q8 / "assembly.json"), read(iq2 / "pinned-files.json")
    expected = {Path(f["path"]).name: (f["size"], f["lfs"]["oid"]) for f in assembly["files"]}
    retained = {f["path"]: f["size"] for f in original["files"]}
    lookup = assembly["lookup"]
    expected[lookup["file"]] = (retained[shared["shared_target"]], lookup["sha256"])
    rows = inventory["dedicated"]
    if (len(rows) != 9 or len(retained) != 6 or sum(r["size"] for r in rows) != DEDICATED_BYTES
            or expected != {r["file"]: (r["size"], r["sha256"]) for r in rows}
            or lookup["source_sha256"] != shared["shared_sha256"] or assembly["revision"] != backbone.REVISION):
        raise ValueError("1017 assembly does not match the archived recovery inventory")
    result = identities(q8, iq2, {r["file"]: stamp(r) for r in rows}, retained, shared["alias"], shared["shared_target"])
    if probe:
        result["publication"] = publication(q8, read(q8 / "backbone-verified.json"))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    location = cli.add_mutually_exclusive_group(required=True)
    location.add_argument("--archive", type=Path)
    location.add_argument("--root", type=Path, help="on the workstation, also check physical file identities")
    cli.add_argument("--probe", action="store_true", help="compare the publisher's backbone headers on the workstation")
    cli.add_argument("--postboot", action="store_true", help="include the completed, independently graded reference")
    cli.add_argument("--tokenizer", type=Path, help="pinned upstream tokenizer on the local analysis host")
    cli.add_argument("--out", type=Path, help="optional fresh JSON report")
    args = cli.parse_args()
    if args.probe and not args.root:
        cli.error("the publication check requires local access to the actual dedicated files")
    archive = args.archive or args.root / "reviewer-v8"
    folder = archive / (RECOVERY if args.root else "q8-" + RECOVERY)
    result = recovery(archive, folder)
    if args.postboot:
        tokenizer = upstream(args.tokenizer) if args.tokenizer else station_tokenizer(archive)
        result["postboot"] = postboot(archive, folder, tokenizer)
    print("Shared recovery evidence", digest(result))
    if args.root:
        result["station"] = workstation(args.root, folder, probe=args.probe)
        print("Dedicated inventory", digest(result["station"]["dedicated"]))
    if args.out:
        write(args.out, result)


if __name__ == "__main__":
    main()
