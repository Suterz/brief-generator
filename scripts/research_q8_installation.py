"""Check the completed local 1214 installation receipts against the deployment's mapped files."""
import argparse
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import DIRECTORY, FILES, METADATA, PIN, RESERVE, TABLE_SHA, TEMPLATE_SHA


def check_inventory(directory):
    """Replay the installer's metadata and file stamps; the installer hashes the actual GGUF files."""
    receipt = read(directory / "verified.json")
    info = read(directory / "inventory.json")
    if read(directory / "pin.json") != PIN or receipt["pin"] != PIN or receipt["api_usd"] != 0:
        raise ValueError("unexpected installation identity or spend")
    if (info["counts"] != {"MXFP4": 120, "BF16": 351, "F32": 571, "Q8_0": 1}
            or digest(info) != receipt["inventory_sha256"] or digest(info["shards_2_to_9"]) != TABLE_SHA
            or (info["token_ids"], info["merges"]) != (129280, 127741)):
        raise ValueError("tensor or vocabulary inventory mismatch")
    if (any(sha(directory / name) != pin for name, pin in METADATA.items())
            or sha(directory / "embedded.jinja") != TEMPLATE_SHA
            or info["text_config"] != read(directory / "config.json")["text_config"]):
        raise ValueError("template, tokenizer or trained model configuration changed")
    snapshots = receipt["snapshots"]
    if ({k: v["st_size"] for k, v in snapshots.items()} != {Path(f["path"]).name: f["size"] for f in FILES}
            or len({(v["st_dev"], v["st_ino"]) for v in snapshots.values()}) != len(FILES)
            or any(v["st_mtime_ns"] > v["st_ctime_ns"] for v in snapshots.values())):
        raise ValueError("unexpected shard stamps or multiple names for one file")
    if (receipt["free_after"] < RESERVE or receipt["free_before"] < RESERVE
            or receipt["finished_epoch"] <= receipt["started_epoch"]):
        raise ValueError("missing disk reserve or invalid installation interval")
    return receipt, info


def installation(worker, *, directory=None):
    directory = directory or worker / "metadata"
    receipt, info = check_inventory(directory)
    launch, start, end = (read(worker / name) for name in ("launch.json", "started.json", "ended.json"))
    if ((worker / "exit-code").read_text().strip() != "0" or end["code"] != 0
            or launch["cmd"] != start["cmd"] or "scripts.fetch_deepseek_1214" not in launch["cmd"]
            or not start["epoch"] <= receipt["started_epoch"] < receipt["finished_epoch"] <= end["epoch"]):
        raise ValueError("no complete, matching installer execution")
    log = (worker / "run.log").read_text().splitlines()
    verified = [line.split() for line in log if line.startswith("verified ")]
    if [(row[1], row[2]) for row in verified] != [(Path(f["path"]).name, f["lfs"]["oid"]) for f in FILES]:
        raise ValueError("missing or changed per-shard verification log")
    return {
        "run": worker.name, "revision": launch["revision"], "after": start["prior"], "pin_sha256": digest(PIN),
        "inventory_sha256": digest(info), "verified_sha256": sha(directory / "verified.json"),
        "snapshots_sha256": digest(receipt["snapshots"]), "log_sha256": sha(worker / "run.log"),
        "counts": info["counts"], "token_ids": info["token_ids"], "merges": info["merges"],
        "bytes": sum(f["size"] for f in FILES), "disk_free_before": receipt["free_before"],
        "disk_free_after": receipt["free_after"], "elapsed_seconds": round(end["epoch"] - start["epoch"], 3),
        "finished_epoch": receipt["finished_epoch"], "api_usd": receipt["api_usd"],
        "interruptions": [line for line in log if line.startswith("interrupted ")],
        "shards": [{**item, "elapsed_seconds": round(float(row[3]), 3)}
                   for row, item in zip(verified, FILES, strict=True)],
    }


def check_mapping(folder, directory):
    """Prove the server used the published files verified by this installation, including shard 8."""
    receipt, info = check_inventory(directory)
    live, loaded = (read(folder / name) for name in ("runtime.json", "loaded.json"))
    path = Path(live["props"]["model_path"])
    expected = {str(path.parent / file): meta["st_ino"] for file, meta in receipt["snapshots"].items()}
    config = info["text_config"]
    if (path.parent.name != DIRECTORY or path.name != Path(FILES[0]["path"]).name
            or loaded["mapped_shards"] != expected or loaded["tensors"] != info["counts"]
            or loaded["token_ids"] != info["token_ids"] or loaded["merges"] != info["merges"]
            or loaded["expert_metadata"] != {k: config[k] for k in (
                "n_routed_experts", "num_experts_per_tok", "n_shared_experts")}
            or live["props"]["chat_template"].rstrip("\n") != (directory / "embedded.jinja").read_text().rstrip("\n")
            or read(folder / "environment.json")["started_epoch"] < receipt["finished_epoch"]):
        raise ValueError("live runtime does not correspond to this verified installation")
    return {"snapshots_sha256": digest(receipt["snapshots"]), "verified_sha256": sha(directory / "verified.json"),
            "mapping_sha256": digest(expected)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("worker", type=Path)
    cli.add_argument("--session", type=Path, action="append", default=[], help="completed server panel")
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    result = installation(args.worker)
    result["sessions"] = {p.parent.name: check_mapping(p, args.worker / "metadata") for p in args.session}
    if len(result["sessions"]) != len(args.session):
        raise ValueError("repeated server panel")
    if args.out.resolve().is_relative_to(args.worker.resolve()):
        raise ValueError("keep the installer receipts immutable")
    with args.out.open("xb") as stream:
        stream.write(canonical(result) + b"\n")
    print(result["run"], len(result["shards"]), "shards", result["bytes"], "bytes",
          result["elapsed_seconds"], "s", "free", result["disk_free_after"], "bytes", len(args.session), "mappings")


if __name__ == "__main__":
    main()
