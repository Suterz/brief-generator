from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read, save
from briefgen.runtime import sha
from scripts import research_q8_installation as audit
from scripts.research_q8_audit import check_profile


class DeploymentTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.worker = root / "install"
        directory = self.worker / "metadata"
        directory.mkdir(parents=True)
        self.meta = directory
        self.panel = root / "run" / "panel"
        self.panel.mkdir(parents=True)
        self.names = [Path(f["path"]).name for f in audit.FILES]
        self.model = root / audit.DIRECTORY / self.names[0]
        template = directory / "embedded.jinja"
        template.write_text("template\n")
        config = {"n_routed_experts": 256, "num_experts_per_tok": 6, "n_shared_experts": 1}
        save(directory / "config.json", {"text_config": config})
        sample = {"text_config": config, "counts": {"MXFP4": 120, "BF16": 351, "F32": 571, "Q8_0": 1},
                  "shards_2_to_9": ["table"], "token_ids": 129280, "merges": 127741}
        save(directory / "inventory.json", sample)
        save(directory / "pin.json", audit.PIN)
        snapshots = {name: {"st_ino": i, "st_dev": 3, "st_mtime_ns": 1, "st_ctime_ns": 2, "st_size": row["size"]}
                     for i, (name, row) in enumerate(zip(self.names, audit.FILES), 1)}
        save(directory / "verified.json", {"snapshots": snapshots, "inventory_sha256": digest(sample),
             "pin": audit.PIN, "started_epoch": 10, "finished_epoch": 30, "free_before": audit.RESERVE + 10**12,
             "free_after": audit.RESERVE, "api_usd": 0})
        cmd = ["python", "-m", "scripts.fetch_deepseek_1214"]
        save(self.worker / "launch.json", {"cmd": cmd, "revision": "fixture"})
        save(self.worker / "started.json", {"cmd": cmd, "prior": "reference", "epoch": 9})
        save(self.worker / "ended.json", {"code": 0, "epoch": 31})
        (self.worker / "exit-code").write_text("0\n")
        (self.worker / "run.log").write_text("".join(
            f"verified {name} {f['lfs']['oid']} 1.5 s\n" for name, f in zip(self.names, audit.FILES)))
        self.mock = patch.multiple(audit, METADATA={"config.json": sha(directory / "config.json")},
                                   TEMPLATE_SHA=sha(template), TABLE_SHA=digest(sample["shards_2_to_9"]))
        self.mock.start()
        self.addCleanup(self.mock.stop)
        self.live = {"props": {"model_path": str(self.model), "chat_template": "template"}}
        save(self.panel / "runtime.json", self.live)
        save(self.panel / "environment.json", {"started_epoch": 31})
        save(self.panel / "loaded.json", {"mapped_shards": {
            str(self.model.parent / k): v["st_ino"] for k, v in snapshots.items()},
            "tensors": sample["counts"], "token_ids": 129280, "merges": 127741, "expert_metadata": config})

    def test_installation_requires_nine_hashes_and_matching_stamps(self):
        report = audit.installation(self.worker)
        self.assertEqual(report["bytes"], 514_520_947_494)
        mapping = audit.check_mapping(self.panel, self.meta)
        self.assertEqual(mapping["verified_sha256"], report["verified_sha256"])
        path = self.worker / "run.log"
        path.write_text(path.read_text().replace(self.names[7], "other-engram.gguf"))
        with self.assertRaisesRegex(ValueError, "per-shard"):
            audit.installation(self.worker)
        path = self.panel / "loaded.json"
        record = read(path)
        record["mapped_shards"][str(self.model.parent / self.names[7])] += 10
        save(path, record)
        with self.assertRaisesRegex(ValueError, "installation"):
            audit.check_mapping(self.panel, self.meta)

    def test_identity_alone_cannot_excuse_changed_routing_or_template(self):
        path = self.panel / "loaded.json"
        record = read(path)
        record["expert_metadata"]["num_experts_per_tok"] = 4
        save(path, record)
        with self.assertRaisesRegex(ValueError, "live runtime"):
            audit.check_mapping(self.panel, self.meta)
        (self.meta / "embedded.jinja").write_text("another template")
        with self.assertRaisesRegex(ValueError, "template"):
            audit.installation(self.worker)

    def test_arguments_must_match_protocol_even_if_identity_was_rewritten(self):
        flags = ["-t", "8", "-cmoe", "--moe-cache-mib", "4096", "--reasoning", "on", "--reasoning-format",
                 "deepseek", "--reasoning-budget", "12000", "--chat-template-file",
                 str(self.model.parent / "embedded.jinja"), "--no-warmup", "-ngl", "40",
                 "--chat-template-kwargs", '{"reasoning_effort": "low"}']
        self.live["model"] = {"model": "deepseek-1214-q8", "context_tokens": 24576, "flags": flags}
        self.live["props"]["default_generation_settings"] = {"params": {
            "top_k": 40, "top_p": 1.0, "min_p": 0.05000000074505806, "mirostat": 0,
            "repeat_penalty": 1.0, "frequency_penalty": 0.0, "presence_penalty": 0.0,
            "speculative.types": "none", "samplers": ["penalties", "dry", "top_n_sigma", "top_k", "typ_p",
                                                     "top_p", "min_p", "xtc", "temperature"]}}
        self.live["arguments"] = ["llama-server", "-m", str(self.model), "--host", "127.0.0.1", "--port", "8123",
                                  "-c", "24576", "-ngl", "99", "-np", "1", "--jinja", *flags]
        check_profile(self.live)
        self.live["arguments"].extend(["--override-kv", "untrained-routing"])
        flags.extend(["--override-kv", "untrained-routing"])
        with self.assertRaisesRegex(ValueError, "pinned"):
            check_profile(self.live)
        self.live["props"]["default_generation_settings"]["params"]["top_k"] = 3
        with self.assertRaisesRegex(ValueError, "sampler"):
            check_profile(self.live)
