"""Stage and verify the complete pinned 1214 Q8_0 package on the research workstation."""
import argparse
from collections import Counter
import fcntl
import hashlib
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import shutil
import struct
import time
from urllib.request import Request, urlopen

from briefgen.contracts import digest, read, save
from briefgen.runtime import sha
from scripts.assemble_deepseek_q8 import value_offset


MODEL = "deepseek-1214-q8"
DIRECTORY = "deepseek-1214-q8-d84dcde"
REPO = "unsloth/DeepSeek-V4.1-Flash-1214-GGUF"
REVISION = "d84dcdef7b153330554f89c54070152486b12b8f"
OFFICIAL = "deepseek-ai/DeepSeek-V4.1-Flash-1214"
UPSTREAM = "1589ebaad349c28fa53ee02584ff0b48c1728522"
METADATA = {
    "config.json": "8be45ce0476004a3f529fd896115a4a2e800a129ad2d3ec05b16050f52e21879",
    "tokenizer_config.json": "6ac8c8dc065ed118161d02dd532749ae3f52c243deac27872134fae2f50d8547",
    "tokenizer.json": "c90dfa01249db1be4245780a052ede752e1361c612ac6d08e2bdada7d599476b",
    "chat_template.jinja": "fdcec095c496ddd4f7bf5272d906814a2f59c781a9a5075feefa6eae337b9910",
}
TEMPLATE_SHA = "0bafd715f47eba5e428028ee0f274e4774c9b15f4aae5bc31195b32c6eeb6b74"
TABLE_SHA = "1a7dc5bf0d0de65f75c74e3d7e6f4b0b37e0971dc92bca548ec799ba4314dd5e"
PINS = (
    (5_782_086, "e2fde950acb6b31e84794cb4430c167704cd87d0205842b1820b52ac3e6026db"),
    (50_536_121_984, "db76c0559ffb64e00f85c29dac0000fca0e62283665d94b6b4eeff35b8b63c46"),
    (50_536_121_984, "6a301995df871af7fe5bac94fe2f1aa6047c6c5f50fa6f5c223d52754bc71117"),
    (50_536_122_016, "5e07fbb216cc15bebc37b79e059e7a2bac42160004a37da14aca3aff6db65b70"),
    (50_536_122_016, "9017154a203919d46126dbd0b645eff906fd0dedb4d304871fce27bfe50a8ec2"),
    (50_536_122_016, "70ae99f7b08c78f4623546198225db72f7e61e4ae1d60b03f87c029c1887a7a6"),
    (36_097_230_048, "86e6a11e6e2c291e80328b0a44df098c1c50288a969a92073d5e30bf06c31d78"),
    (208_902_215_392, "0028dae06aef88321440d5177aee668f07075ab3b271984696aada010c3e0f02"),
    (16_835_109_952, "7c7febad3bab6b3dd16f4e6d50c9811c76ef2524b04040aa827d47af666faa02"),
)
FILES = [{"path": f"Q8_0/DeepSeek-V4.1-Flash-1214-Q8_0-{i:05d}-of-00009.gguf",
          "size": size, "lfs": {"oid": checksum}} for i, (size, checksum) in enumerate(PINS, 1)]
PIN = {"repo": REPO, "revision": REVISION, "files": FILES,
       "upstream": {"repo": OFFICIAL, "revision": UPSTREAM, "files": METADATA},
       "embedded_template_sha256": TEMPLATE_SHA, "tensor_table_sha256": TABLE_SHA}
RESERVE = 80_000_000_000
CHUNK = 2 ** 31


def manifest():
    with urlopen(f"https://huggingface.co/api/models/{REPO}/tree/{REVISION}/Q8_0", timeout=45) as response:
        rows = sorted(json.load(response), key=lambda row: row["path"])
    published = [{"path": r["path"], "size": r["size"], "lfs": {"oid": r["lfs"]["oid"]}} for r in rows]
    if published != FILES:
        raise ValueError("publisher's Q8_0 inventory differs from the nine frozen size and SHA-256 pins")
    return PIN


def metadata(directory=None):
    result = {}
    for name, expected in METADATA.items():
        path = directory / name if directory is not None else None
        if path is not None and path.exists():
            data = path.read_bytes()
        else:
            with urlopen(f"https://huggingface.co/{OFFICIAL}/resolve/{UPSTREAM}/{name}", timeout=45) as stream:
                data = stream.read(8 * 1024**2)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"upstream metadata mismatch: {name}")
        if path is not None and not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
        result[name] = data
    return result


def array_strings(data, name, values):
    pos = value_offset(data, name, 9)
    if struct.unpack_from("<IQ", data, pos) != (8, len(values)):
        raise ValueError(f"unexpected tokenizer array: {name}")
    pos += 12
    for i in range(len(values)):
        size, = struct.unpack_from("<Q", data, pos)
        pos += 8
        if data[pos:pos + size] != values[i].encode():
            raise ValueError(f"tokenizer mismatch at {name}[{i}]")
        pos += size


def header(data, upstream):
    if len(data) != PINS[0][0] or hashlib.sha256(data).hexdigest() != PINS[0][1]:
        raise ValueError("invalid GGUF metadata shard")
    model = json.loads(upstream["config.json"])["text_config"]
    for key, field in (("block_count", "num_hidden_layers"), ("expert_count", "n_routed_experts"),
                       ("expert_used_count", "num_experts_per_tok"), ("expert_shared_count", "n_shared_experts"),
                       ("engram.pad_token_id", "engram_pad_token_id")):
        offset = value_offset(data, f"deepseek41.{key}".encode(), 4)
        if struct.unpack_from("<I", data, offset)[0] != model[field]:
            raise ValueError(f"invalid model header: {key}")
    layers = struct.unpack_from("<IQII", data, value_offset(data, b"deepseek41.ple.layers", 9))
    if layers != (4, 2, *model["engram_layer_ids"]):
        raise ValueError("unexpected Engram layers")
    vocab = json.loads(upstream["tokenizer.json"])
    tokens = {v: k for k, v in vocab["model"]["vocab"].items()}
    tokens.update({row["id"]: row["content"] for row in vocab["added_tokens"]})
    array_strings(data, b"tokenizer.ggml.tokens", tokens)
    array_strings(data, b"tokenizer.ggml.merges", vocab["model"]["merges"])
    tokenizer = json.loads(upstream["tokenizer_config.json"])
    for name in ("bos", "eos", "pad"):
        key = "padding" if name == "pad" else name
        offset = value_offset(data, f"tokenizer.ggml.{key}_token_id".encode(), 4)
        if tokens[struct.unpack_from("<I", data, offset)[0]] != tokenizer[f"{name}_token"]["content"]:
            raise ValueError(f"tokenizer special ID mismatch: {name}")
    pos = value_offset(data, b"tokenizer.chat_template", 8)
    size, = struct.unpack_from("<Q", data, pos)
    template = data[pos + 8:pos + 8 + size]
    if hashlib.sha256(template).hexdigest() != TEMPLATE_SHA:
        raise ValueError("embedded 1214 template mismatch")
    return template, {"token_ids": len(tokens), "merges": len(vocab["model"]["merges"]),
                      "text_config": model, "padding": "tokenizer EOS 1, Engram 2"}


def tensor_table(data, index):
    count, fields = struct.unpack_from("<QQ", data, 8)
    for key, dtype, fmt, expected in ((b"split.no", 2, "<H", index - 1), (b"split.count", 2, "<H", 9),
                                     (b"split.tensors.count", 5, "<i", 1043)):
        offset = value_offset(data, key, dtype)
        if struct.unpack_from(fmt, data, offset)[0] != expected:
            raise ValueError(f"shard {index} has inconsistent {key}")
    if fields != 3 or not 0 < count <= 1043:
        raise ValueError("unexpected tensor-shard header")
    pos = offset + 4
    table = []
    for _ in range(count):
        size, = struct.unpack_from("<Q", data, pos)
        pos += 8
        name = data[pos:pos + size].decode()
        pos += size
        dims, = struct.unpack_from("<I", data, pos)
        pos += 4
        if dims not in range(1, 5):
            raise ValueError("invalid tensor shape")
        *shape, kind, start = struct.unpack_from("<" + "Q" * dims + "IQ", data, pos)
        pos += dims * 8 + 12
        table.append([name, shape, kind, start])
    return table


def inventory(headers, upstream):
    template, info = header(headers[0], upstream)
    tables = [tensor_table(data, i) for i, data in enumerate(headers[1:], 2)]
    if digest(tables) != TABLE_SHA:
        raise ValueError("tensor names, shapes, types or offsets changed")
    types = {0: "F32", 8: "Q8_0", 30: "BF16", 39: "MXFP4"}
    counts = Counter(types[row[2]] for table in tables for row in table)
    return template, {**info, "counts": dict(counts), "shards_2_to_9": tables}


def location(directory, item):
    return directory / Path(item["path"]).name


def snapshot(path):
    st = path.stat(follow_symlinks=False)
    if path.is_symlink() or not path.is_file() or st.st_nlink != 1:
        raise ValueError(f"expected one dedicated regular file: {path}")
    return {key: getattr(st, key) for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")}


def check_space(directory, items):
    need = RESERVE
    for item in items:
        path = location(directory, item)
        partial = path.with_suffix(".gguf.part")
        if path.is_symlink() or partial.is_symlink() or (path.exists() and partial.exists()):
            raise ValueError(f"ambiguous download target: {path}")
        present = path if path.exists() else partial
        size = snapshot(present)["st_size"] if present.exists() else 0
        if size > item["size"] or (path.exists() and size != item["size"]):
            raise ValueError(f"unexpected existing shard size: {path}")
        need += item["size"] - size
    free = shutil.disk_usage(directory).free
    if free < need:
        raise ValueError("insufficient free storage for the remaining bytes and 80 GB reserve")
    return free


def byte_range(item, first, last):
    req = Request(f"https://huggingface.co/{REPO}/resolve/{REVISION}/{item['path']}",
                  headers={"Range": f"bytes={first}-{last}", "Accept-Encoding": "identity"})
    response = urlopen(req, timeout=90)
    if response.status != 206 or response.headers.get("Content-Range") != f"bytes {first}-{last}/{item['size']}":
        response.close()
        raise ValueError(f"unexpected range response: {item['path']} {first}-{last}")
    return response


def download(directory, item):
    target = location(directory, item)
    partial = target.with_suffix(".gguf.part")
    if not target.exists():
        with partial.open("ab") as dst:
            failures = 0
            while dst.tell() < item["size"]:
                first = dst.tell()
                last = min(first + CHUNK, item["size"]) - 1
                if shutil.disk_usage(directory).free < RESERVE + last - first + 1:
                    raise ValueError("working reserve would be consumed")
                try:
                    with byte_range(item, first, last) as response:
                        while dst.tell() <= last:
                            block = response.read(min(4 * 1024**2, last + 1 - dst.tell()))
                            if not block:
                                raise IncompleteRead(b"")
                            dst.write(block)
                except (OSError, IncompleteRead) as error:
                    failures += 1
                    print("interrupted", target.name, dst.tell(), type(error).__name__, failures, flush=True)
                    if failures >= 5:
                        raise
                    time.sleep(2 ** failures)
                    continue
                failures = 0
                dst.flush()
                print(time.time(), target.name, dst.tell(), "/", item["size"], flush=True)
            os.fsync(dst.fileno())
    source = target if target.exists() else partial
    before = snapshot(source)
    if before["st_size"] != item["size"] or sha(source) != item["lfs"]["oid"] or snapshot(source) != before:
        raise ValueError(f"size, identity or SHA-256 mismatch: {source}; retained for investigation")
    if source == partial:
        partial.chmod(0o400)
        target.hardlink_to(partial)
        partial.unlink()
    return snapshot(target)


def installed(directory):
    receipt = read(directory / "verified.json")
    if receipt["pin"] != PIN or receipt["snapshots"] != {
            location(directory, item).name: snapshot(location(directory, item)) for item in FILES}:
        raise ValueError("1214 verification or installed shard identity changed")
    first = location(directory, FILES[0])
    template = directory / "embedded.jinja"
    if sha(first) != PINS[0][1] or sha(template) != TEMPLATE_SHA:
        raise ValueError("1214 metadata or template changed")
    return first, template, PIN


def install(directory):
    directory.mkdir(exist_ok=True)
    if directory.is_symlink():
        raise ValueError("use a new dedicated model directory")
    with (directory / "download.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_NB | fcntl.LOCK_EX)
        pin = manifest()
        if (directory / "pin.json").exists() and read(directory / "pin.json") != pin:
            raise ValueError("existing pin differs")
        if (directory / "verified.json").exists():
            installed(directory)
            return
        save(directory / "pin.json", pin)
        started = time.time()
        free = check_space(directory, FILES)
        upstream = metadata(directory)
        records, headers = {}, []
        for index, item in enumerate(FILES):
            check_space(directory, FILES[index:])
            start = time.time()
            path = location(directory, item)
            records[path.name] = download(directory, item)
            print("verified", path.name, item["lfs"]["oid"], time.time() - start, "s", flush=True)
            with path.open("rb") as stream:
                headers.append(stream.read(131072 if index else item["size"]))
        template, info = inventory(headers, upstream)
        template_file = directory / "embedded.jinja"
        if not template_file.exists():
            with template_file.open("xb") as stream:
                stream.write(template)
        if sha(template_file) != TEMPLATE_SHA:
            raise ValueError("preexisting template differs")
        save(directory / "inventory.json", info)
        save(directory / "verified.json", {"pin": pin, "snapshots": records, "inventory_sha256": digest(info),
                                           "free_before": free, "free_after": check_space(directory, ()),
                                           "started_epoch": started, "finished_epoch": time.time(), "api_usd": 0})
        installed(directory)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, help="install under this workstation root; omit to inspect headers only")
    args = cli.parse_args()
    os.umask(0o077)
    if args.root is None:
        manifest()
        headers = []
        for i, item in enumerate(FILES):
            with byte_range(item, 0, 131071 if i else item["size"] - 1) as response:
                headers.append(response.read())
        _, report = inventory(headers, metadata())
        print("header check only", report["counts"], report["token_ids"], report["merges"])
        return
    with (args.root / "reviewer-v8/qualification-worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        install(args.root / "models" / DIRECTORY)


if __name__ == "__main__":
    main()
