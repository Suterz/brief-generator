"""Offline web-bundle round trips. Only the HTTP responses are simulated; no model is started."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from analysis.integrated_revisions import authenticated_key, fixture_answer
from briefgen.contracts import digest, read
from briefgen.educational_quality import ACTIVE_MANIFEST
from briefgen.repair_budget import ENVIRONMENT_KEY, verify_budget
from briefgen.review_bundle import bind
from briefgen.reviewer_integrated import messages, schema_for
from briefgen.runtime import sha
from scripts import research_integrated_workflow as workflow
from scripts.research_q8_audit import read_session, upstream
from scripts.research_q8_capture import body, capture, expected_text
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_integrated import MODEL, WEIGHTS, baseline, originals


FIXTURES = "50e3901ce635e7f1082963f1ab03ff7e70252d345d07b5e439d90063362adeb4"


def fixture_input(root, bundle, retrieval, revision):
    """Start an independent test from the pinned artifact, never from the archived job."""
    source = root / "input"
    source.mkdir()
    first_write(source / "bundle.json", bundle)
    snapshots = source / "retrieval"
    snapshots.symlink_to(retrieval.resolve(strict=True), target_is_directory=True)
    saved = read(source / "bundle.json")
    if bind(saved, snapshots).revision != revision:
        raise ValueError("isolated fixture lost its source bindings")
    return saved, snapshots


def transport(folder, profile, tokenizer, items, comparisons, *, unresolved=()):
    """Use a temporary capture folder. Do not mix test replies with workstation receipts."""
    for name in ("runtime.json", "loaded.json", "native-probes.json", "environment.json"):
        (folder / name).symlink_to((profile / name).resolve())
    model = read_session(folder, MODEL)
    if digest(model) != WEIGHTS:
        raise ValueError("profile changed")
    call = SimpleNamespace(out=folder, endpoint="offline", identity=model)

    def tokens(text):
        return tokenizer.encode(text, add_special_tokens=False).ids

    def api(_, route, data):
        if route == "/apply-template":
            return {"prompt": expected_text(data, False)}
        if route == "/tokenize":
            return {"tokens": tokens(data["content"])}
        raise ValueError("unexpected request in offline test")

    def transact(binding, request, render):
        label = binding["label"]
        first_write(folder / f"{label}.attempt.json", binding)
        answer = json.loads(fixture_answer(items if label == "review-01" else []))
        if unresolved:
            answer["unresolved"] = list(unresolved)
        if comparisons:
            answer["basis"] = [dict.fromkeys(("asserted", "established", "impact"), answer["basis"])]
        final = json.dumps(answer, ensure_ascii=False)

        def completion(endpoint, data, timeout):
            if endpoint != "offline" or data != request or timeout != 4200:
                raise ValueError("changed dispatch")
            trace = "Simulated transport."
            generated = len(tokens(trace)) + len(tokens("</think>```json\n" + final + "\n```<｜end▁of▁sentence｜>"))
            return {"id": "fixture-" + label, "model": model["files"][0]["path"],
                    "choices": [{"finish_reason": "stop", "message": {"content": final, "reasoning_content": trace}}],
                    "usage": {"prompt_tokens": render["tokens"], "completion_tokens": generated},
                    "timings": {"prompt_ms": 1, "predicted_ms": 1}}

        with patch("scripts.research_q8_capture.api", api), patch("scripts.diagnose_reasoning.api", api), \
                patch("scripts.diagnose_reasoning.completion", completion), redirect_stdout(StringIO()):
            capture(call, label, request["messages"], schema=request["response_format"]["json_schema"]["schema"],
                    seed=request["seed"], expected={"rendered_sha256": render["prompt_sha256"]})
        return folder

    return transact


def check(archive, source, tokenizer, *, lesson_first=False):
    if ENVIRONMENT_KEY in os.environ:
        raise ValueError("fixture tests must use disposable ledgers")
    root, manifest, prior = baseline(archive)
    fixtures = read(root.parent / "integrated-fixtures-v1.json")
    if digest(fixtures) != FIXTURES:
        raise ValueError("historical application fixtures changed")
    profile = archive / "q8-1214-diagnostic-220b44f/panel/premises-1437"
    key, cases = authenticated_key(root, manifest, "historical"), read(ACTIVE_MANIFEST)
    rows = []
    for ref, original in originals(root, manifest, [("historical", n) for n in range(1, 34)]):
        name = ref["case"]
        record, fixture = key[name], fixtures["historical"][name]
        path = source / cases[record["variant"]][record["topic"]]
        bundle = read(path / "bundle.json")
        if digest(bundle) != fixture["bundle"] or original.revision != fixture["revision"]:
            raise ValueError("different input brief")
        changes = fixture.get("fixture", [])
        for comparisons in (False, True):
            with TemporaryDirectory() as temp:
                out = Path(temp) / "trial"
                saved, snapshots = fixture_input(Path(temp), bundle, path / "retrieval", original.revision)
                send = transport(Path(temp), profile, tokenizer, changes, comparisons)
                invoke = workflow.q8_reviewer(tokenizer, send, seed=437, prior_ids=prior)
                result = workflow.trial(saved, snapshots, out, invoke,
                                        ledger=out / "repair-ledger.sqlite3", comparisons=comparisons,
                                        lesson_first=lesson_first)
                verify_budget(result["repair_budget"], result)
                if (result["status"] != "accept" or result["qualification_credit"] or result["release"]
                        or result["accepted_sha256"] != fixture.get("candidate_sha256", fixture["bundle"])
                        or len(result["history"]) != 1 + bool(changes)
                        or len(result["repair_history"]) != int(bool(changes))):
                    raise ValueError(f"{name}: incorrect application, review count or ticket charge")
                for n, row in enumerate(result["history"], 1):
                    step = out / f"review-{n:02}"
                    rev = original if n == 1 else bind(read(step / "bundle.json"), path / "retrieval")
                    expected = body(messages(rev, comparisons=comparisons, lesson_first=lesson_first),
                                    schema=schema_for(rev, comparisons=comparisons))
                    returned = read(step / "return.json")
                    receipt, audit = returned["receipt"], returned["receipt"]["audit"]
                    if (row["return_sha256"] != digest(returned) or audit["request_sha256"] != digest(expected)
                            or audit["token_ids_sha256"] != audit["upstream_ids_sha256"]
                            or receipt["attempt"]["token"] != row["token"] or not returned["execution"]
                            or n == 2 and rev.revision != fixture["changed"]):
                        raise ValueError(f"{name}: changed review input or receipt")
                    rows.append({"position": ref["position"], "comparisons": comparisons, "round": n,
                                 "revision": rev.revision, "request": audit["request_sha256"],
                                 "prompt": audit["rendered_sha256"], "token_ids": audit["token_ids_sha256"],
                                 "tokens": receipt["prompt_tokens"], "ticket": row.get("ticket")})
    return {"fixture_sha256": FIXTURES, "model_profile": WEIGHTS, "http": "simulated", "model_calls": 0,
            "qualification_credit": 0, "code": sha(Path(__file__)), "workflow": sha(Path(workflow.__file__)),
            "requests": rows, "lesson_first": lesson_first}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("archive", "source", "tokenizer", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--lesson-first", action="store_true")
    args = parser.parse_args()
    report = check(args.archive, args.source, upstream(args.tokenizer), lesson_first=args.lesson_first)
    if not args.out.exists():
        first_write(args.out, report)
    if read(args.out) != report:
        raise ValueError("offline transport results changed")
    print(digest(report), len(report["requests"]), "offline renders")
