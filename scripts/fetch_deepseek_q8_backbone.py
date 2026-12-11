"""Fetch pinned DeepSeek Q8 backbone shards without duplicating the Engram."""
import argparse
import fcntl
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.request import urlopen

from briefgen.contracts import read, save


REPO = "unsloth/DeepSeek-V4.1-Flash-1017-GGUF"
REVISION = "dfcee0ec8d6b874c6663eca0fc55d90ab32534c8"
QUANT = "UD-Q8_K_XL"
ENGRAM_BYTES = 202_758_032_592
ENGRAM_SHA = "12df293355efbd104b088a77e13ee22410fb1ec3f7ab3863947f09896e64bec7"
BACKBONE_BYTES = 305_618_730_605
DISK_RESERVE = 200_000_000_000  # includes headroom for a separate local IQ4_NL Engram copy


def manifest():
    with urlopen(f"https://huggingface.co/api/models/{REPO}/tree/{REVISION}/{QUANT}", timeout=30) as response:
        files = sorted(json.load(response), key=lambda item: item["path"])
    expected = [f"{QUANT}/DeepSeek-V4.1-Flash-1017-{QUANT}-{index:05d}-of-00009.gguf"
                for index in range(1, 10)]
    if [item["path"] for item in files] != expected:
        raise ValueError("unexpected shard inventory at the pinned revision")
    engram = files.pop(7)
    if engram["size"] != ENGRAM_BYTES or engram["lfs"]["oid"] != ENGRAM_SHA:
        raise ValueError("Engram shard differs from the pinned header investigation")
    if sum(item["size"] for item in files) != BACKBONE_BYTES:
        raise ValueError("unexpected pinned backbone size")
    return {"repo": REPO, "revision": REVISION, "engram": engram,
            "files": [{"path": item["path"], "size": item["size"], "lfs": {"oid": item["lfs"]["oid"]}}
                      for item in files]}


def verified(path, item):
    if path.stat().st_size != item["size"]:
        return False
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest() == item["lfs"]["oid"]


def fetch(directory, item):
    if not re.fullmatch(r"[0-9a-f]{64}", item["lfs"]["oid"]):
        raise ValueError("invalid pinned SHA-256")
    target = directory / Path(item["path"]).name
    if target.exists():
        if not verified(target, item):
            raise ValueError(f"existing shard does not match pin: {target.name}")
        return
    partial = target.with_suffix(".gguf.part")
    url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{item['path']}"
    if not partial.is_file() or partial.stat().st_size < item["size"]:
        subprocess.run(["curl", "--fail", "--location", "--silent", "--show-error",
                        "--retry", "5", "--connect-timeout", "20", "--continue-at", "-",
                        "--limit-rate", "45M", "--output", str(partial), url], check=True)
    if not verified(partial, item):
        raise ValueError(f"downloaded shard does not match pin: {partial.name}")
    target.hardlink_to(partial)  # publish without replacing any existing file
    partial.unlink()
    print(f"verified {target.name} ({item['size']} bytes)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "download.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        selected = manifest()
        pin = args.out / "backbone-pin.json"
        if pin.is_file() and read(pin) != selected:
            raise ValueError("existing pin is different")
        save(pin, selected)
        remaining = 0
        for item in selected["files"]:
            target = args.out / Path(item["path"]).name
            present = target if target.is_file() else target.with_suffix(".gguf.part")
            remaining += max(0, item["size"] - (present.stat().st_size if present.is_file() else 0))
        if shutil.disk_usage(args.out).free < remaining + DISK_RESERVE:
            raise ValueError("insufficient disk space after reserving Engram and working headroom")
        for item in selected["files"]:
            fetch(args.out, item)
        save(args.out / "backbone-verified.json", selected)


if __name__ == "__main__":
    main()
