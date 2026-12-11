"""Stage a separately verified IQ4_NL lookup and the original IQ2 template."""
import argparse
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import shutil
import struct
from tempfile import NamedTemporaryFile

from briefgen.contracts import read, save
from briefgen.runtime import sha
from scripts.fetch_deepseek_q8_backbone import QUANT, REVISION


LOOKUP = "DeepSeek-V4.1-Flash-Engram-IQ4_NL.gguf"


def value_offset(header, key, type_id):
    marker = struct.pack("<Q", len(key)) + key + struct.pack("<I", type_id)
    if header[:8] != b"GGUF\x03\x00\x00\x00" or header.count(marker) != 1:
        raise ValueError(f"GGUF header does not uniquely identify {key!r}")
    return header.index(marker) + len(marker)


def original_template(source):
    with source.open("rb") as stream:
        head = stream.read(8 * 1024 * 1024)
    offset = value_offset(head, b"tokenizer.chat_template", 8)
    size, = struct.unpack_from("<Q", head, offset)
    start = offset + 8
    if not 0 < size <= len(head) - start:
        raise ValueError("template extends past bounded metadata")
    return head[start:start + size]


def assemble_lookup(source, expected_sha, target):
    if shutil.disk_usage(target.parent).free < source.stat().st_size + 80_000_000_000:
        raise ValueError("insufficient room for a separate lookup copy and workstation reserve")
    source_hash, copy_hash = sha256(), sha256()
    with NamedTemporaryFile(dir=target.parent, prefix=".lookup-", delete=False) as dst:
        tmp = Path(dst.name)
    try:
        with source.open("rb") as src, tmp.open("wb") as dst:
            header = src.read(4096)
            resplit = bytearray(header)
            for key, expected, replacement in ((b"split.no", 5, 7), (b"split.count", 6, 9)):
                offset = value_offset(header, key, 2)
                if struct.unpack_from("<H", header, offset)[0] != expected:
                    raise ValueError(f"installed lookup does not have the expected {key!r}")
                struct.pack_into("<H", resplit, offset, replacement)
            source_hash.update(header)
            copy_hash.update(resplit)
            dst.write(resplit)
            while block := src.read(8 * 1024 * 1024):
                source_hash.update(block)
                copy_hash.update(block)
                dst.write(block)
            dst.flush()
            os.fsync(dst.fileno())
        if source_hash.hexdigest() != expected_sha or sha(tmp) != copy_hash.hexdigest():
            raise ValueError("source or assembled lookup hash mismatch")
        target.hardlink_to(tmp)
        return copy_hash.hexdigest()
    finally:
        tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iq2", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    backbone = read(args.out / "backbone-verified.json")
    if backbone["revision"] != REVISION:
        raise ValueError("expected the verified Q8 backbone")
    pin = read(args.iq2 / "pinned-files.json")
    hashes = {Path(row["path"]).name: row["lfs"]["oid"] for row in pin["files"]}
    first, = args.iq2.glob("*IQ2_XS-00001-of-00006.gguf")
    if sha(first) != hashes[first.name]:
        raise ValueError("original template shard hash mismatch")
    template = original_template(first)
    with (args.out / "assembly.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        target = args.out / f"DeepSeek-V4.1-Flash-1017-{QUANT}-00008-of-00009.gguf"
        template_path = args.out / "original-iq2-template.jinja"
        if target.exists() or template_path.exists():
            raise ValueError("assembled artifacts already exist; verify their receipts")
        lookup_sha = assemble_lookup(args.iq2 / LOOKUP, hashes[LOOKUP], target)
        with template_path.open("xb") as stream:
            stream.write(template)
        save(args.out / "assembly.json", {"revision": REVISION, "files": backbone["files"],
             "lookup": {"file": target.name, "source_sha256": hashes[LOOKUP], "sha256": lookup_sha},
             "template": {"file": template_path.name, "sha256": sha256(template).hexdigest()}})


if __name__ == "__main__":
    main()
