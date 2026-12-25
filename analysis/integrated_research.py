"""Trace the active research plans and replay resumed drafting inputs without a model or network."""
import argparse
from collections import Counter
from contextlib import nullcontext, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

from analysis.integrated_revisions import authenticated_key
from briefgen import browser, semantic
from briefgen.__main__ import main as prepare
from briefgen.contracts import digest, read
from briefgen.educational_quality import ACTIVE_MANIFEST
from briefgen.protocol import assignment_with_ids
from briefgen.runtime import Calls, generation_schema, sha
from briefgen.workflow import Stop
from scripts import research_integrated_author as author
from scripts.research_benchmark_scope import check_active_packet
from scripts.research_q8_audit import upstream
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_integrated import baseline
from scripts.research_q8_json_repair import decode


FILES = {"inputs": "220c4cbe62d6e385a50a5f1bb9456c457231229d4c51d8045ebb8ade5c57bc4d",
         "resume": "b3ea62821813942486f3d75f048793f1c3dddbf2bcf0e6c2e6da97c34dff32fb"}


def logged(folder, label):
    request = read(folder / f"{label}.input.json")
    response = read(folder / f"{label}.response.json")
    saved = read(folder / f"{label}.json")
    choice, = response["choices"]
    meta, packet, schema = (request[k] for k in ("call", "packet", "schema"))
    check_active_packet(packet)
    if (saved["call"] != meta or digest(packet) != meta["input_sha256"]
            or digest(schema) != meta["schema_sha256"]
            or digest(generation_schema(schema)) != meta["generation_schema_sha256"]
            or choice["finish_reason"] != "stop"
            or decode(choice["message"]["content"], schema) != saved["output"]):
        raise ValueError(f"archived response does not match {label}")
    return packet, saved["output"], {"id": response["id"], "input": digest(packet), "result": digest(saved["output"]),
                                     "utc": datetime.fromtimestamp(response["created"], timezone.utc).isoformat(),
                                     "skill": meta["skill_sha256"], "seconds": saved["wall_seconds"],
                                     "prompt": response["usage"]["prompt_tokens"],
                                     "generated": response["usage"]["completion_tokens"]}


def trace(archive, inputs):
    root, benchmark, _ = baseline(archive)
    labels = authenticated_key(root, benchmark, "historical")
    originals = {row["topic"]: row["bundle_sha256"] for row in labels.values() if row["variant"] == "accepted"}
    manifest = read(ACTIVE_MANIFEST)
    plans, calls, printing = {}, {}, {}
    for topic, path in manifest["accepted"].items():
        file, = inputs.glob(f"*/{topic}/evaluate-01.input.json")
        folder = file.parent
        bundle = read(archive.parent / path / "bundle.json")
        request, proposed, call = logged(folder, "evaluate-01")
        calls[topic + "/evaluate-01"] = call
        plan = assignment_with_ids(proposed)
        if (folder / "web-scope-01.input.json").is_file():
            packet, scope, call = logged(folder, "web-scope-01")
            if packet != {"request": request, "draft_assignment": plan}:
                raise ValueError("scope review belongs to another plan")
            calls[topic + "/web-scope-01"] = call
            rows = scope["requirements"]
            ids = [r["id"] for r in plan["requirements"]]
            plan = {**plan, "searches": scope["searches"], "requirements": [
                {"id": k, "question": rows[k]["question"]} for k in ids if rows[k]["status"] == "required"]}
        if digest(bundle) != originals[topic] or request != bundle["request"] or plan != bundle["assignment"]:
            raise ValueError("research plan changed before delivery")
        used = {k for row in bundle["brief"]["content"]["facts"] for k in row["requirements"]}
        plans[topic] = {"request": digest(request), "assignment": digest(plan), "questions": len(plan["requirements"]),
                        "requirements": digest(plan["requirements"]),
                        "without_fact_link": [r["id"] for r in plan["requirements"] if r["id"] not in used]}
    for file in sorted(inputs.glob("*/16/browse-*.input.json"), key=lambda f: f.name):
        label = file.name.split(".")[0]
        packet, action, call = logged(file.parent, label)
        calls["16/" + label] = call
        if digest(packet["requirements"]) != plans["16"]["requirements"]:
            raise ValueError("changed printing plan")
        row = {"open_gaps": action["open_gaps"]}
        for path in file.parent.glob("research-interruption-*.json"):
            event = read(path)
            if action == event["action"] and file == max(file.parent.glob("browse-*.input.json")):
                row["saved_call"] = event["model_call"]
        printing[label] = row
    if len(calls) != 53 or len({c["id"] for c in calls.values()}) != len(calls):
        raise ValueError("incomplete research history")
    return {"plans": plans, "printing": printing, "calls": calls}


def replay(checkpoint, retrieval, replies, evidence):
    """Exercise --research-from in an isolated job, stopping at its first synthesis request."""
    seen, packets = [], []

    def call(name, _skill, packet, _schema, _tokens):
        if name == "synthesize-01":
            packets.append(packet)
            raise Stop("captured", "Offline research replay")
        original, response, info = logged(replies, name)
        # The older browser sent full previously kept quotes. The current browser
        # sends their previews. Check both forms against the same saved passages.
        changed = packet != original
        if changed:
            passages = {p["id"]: p for p in evidence["passages"]}
            rows = [passages[r["id"]] for r in original["kept_sections"]]
            if original["kept_sections"] != [{"id": p["id"], "quote": p["quote"]} for p in rows]:
                raise ValueError("unrecognized historical passage format")
            original = {**original, "kept_sections": [browser.passage_preview(p) for p in rows]}
        if packet != original:
            raise ValueError(f"{name} changed on browser replay")
        seen.append({"name": name, "historical": info["input"], "replay": digest(packet), "preview_change": changed})
        return response

    with TemporaryDirectory() as directory:
        src, out = Path(directory) / "input", Path(directory) / "out"
        shutil.copytree(checkpoint, src)
        (src / "retrieval").symlink_to(retrieval.resolve(strict=True), target_is_directory=True)
        argv = ["briefgen", "prepare", str(src / "topic-request.json"), "--web", "--research-from", str(src),
                "--out", str(out)]
        call.tandem = lambda _: nullcontext()
        with patch("sys.argv", argv), patch.dict("os.environ", {}, clear=True), \
                patch.object(Calls, "for_tandem", return_value=call), \
                patch("briefgen.browser.search", side_effect=AssertionError("unexpected search")), \
                patch("briefgen.browser.open_page", side_effect=AssertionError("unexpected fetch")), \
                redirect_stdout(StringIO()):
            prepare()
        terminal = read(out / "terminal.json")
        if terminal["status"] != "captured" or len(packets) != 1 or terminal["repair_history"]:
            raise ValueError(f"{checkpoint.name}: unexpected drafting status: {terminal.get('reason')}")
        return packets[0], seen


def analyze(archive, tokenizer):
    directory = archive / "reports-1214/integrated-research-v1"
    inputs, resume = directory / "inputs", directory / "resume"
    bank = archive / "reports-1214/integrated-authoring-v1/originals"
    if ({name: digest(index_files(directory / name)) for name in FILES} != FILES
            or digest(index_files(bank)) != author.ORIGINALS):
        raise ValueError("research archive changed")
    result = trace(archive, inputs)
    manifest = read(ACTIVE_MANIFEST)
    drafts = {}
    for path in sorted(bank.glob("*/*/synthesize-01.input.json")):
        parent, topic = path.parent.relative_to(bank), path.parent.name
        bundle, before, _ = author.source_bundle(archive.parent, manifest, path)
        saved = inputs / parent
        support, = saved.glob("support-*.json")
        revision = int(support.stem.split("-")[-1])
        args = saved, bundle["request"], bundle["assignment"], bundle["evidence"]
        if semantic.packet_for(*args, research_revision=1) != before:
            raise ValueError("first revision lookup did not recover the original input")
        expected = semantic.packet_for(*args, research_revision=revision)
        after, playback = expected, []
        if revision > 1:
            replies = saved if topic == "16" else resume / parent
            origin = Path(read(replies / "resumed-research.json")["source"])
            checkpoint = resume / origin.parent.name / topic
            after, playback = replay(checkpoint, archive.parent / parent / "retrieval", replies, bundle["evidence"])
        if after != expected:
            raise ValueError("inconsistent first draft after resume")
        tokens = [offline_render(tokenizer, author.request(p, "control"))["tokens"] for p in (before, after)]
        drafts[topic] = {"revision": revision, "browser_playback": playback, "historical_input": digest(before),
                         "current_input": digest(after), "q8_prompt_tokens": tokens,
                         "changed_fields": sorted(k for k in after if before[k] != after[k]),
                         "notes": len(after["support_notes"]), "gaps": len(after["research_open_gaps"])}
    return {**result, "drafts": drafts, "archives": FILES, "originals": author.ORIGINALS,
            "code": {Path(f).name: sha(Path(f)) for f in (__file__, browser.__file__, semantic.__file__)},
            "model_calls": 0, "qualification_credit": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = analyze(args.archive, upstream(args.tokenizer))
    if not args.out.exists():
        first_write(args.out, report)
    if report != read(args.out):
        raise ValueError("research replay changed")
    print(digest(report), len(report["calls"]), Counter(k for d in report["drafts"].values() for k in d["changed_fields"]))
