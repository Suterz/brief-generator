"""Isolated 2×2 reasoning and format experiment on frozen claim packets."""
from argparse import ArgumentParser
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time

from briefgen.contracts import TEXT, canonical, choices, digest, obj, read, save, seq, validate
from briefgen.educational_quality import check_manifest
from briefgen.runtime import Calls, completion, generation_schema, process_identity, request
from scripts.probe_focused_review import focused_packet
from scripts.research_benchmark_scope import check_active_key, check_active_request


INSTRUCTIONS = (
    "Independently audit the target claim. Explain what it asserts, the governing relationship, "
    "which conditions or variables determine the result and what fixes or leaves them open, "
    "then judge whether the conclusion follows at its stated strength. Return supported, "
    "unsupported, or uncertain, and name the decisive gap if one exists. Use only the numbered "
    "evidence as source support; contextual claims are not independently established facts. "
    "Use the target's conditional wording to set its scope, not as independent evidence."
)
SCHEMA = obj(claim=TEXT, relationship=TEXT, conditions=seq(TEXT, 0, 8),
             verdict=choices("supported", "unsupported", "uncertain"), rationale=TEXT)
EXTRACTION = obj(verdict=choices("supported", "unsupported", "uncertain"),
                 relationship=TEXT, conditions=seq(TEXT, 0, 8), rationale=TEXT)
TARGETS = (
    ("flawed", "02", "steps/2", 0), ("flawed", "02", "steps/2", 1),
    ("accepted", "02", "steps/2", 2),
    ("accepted", "03", "conclusion", 0), ("accepted", "28", "conclusion", 1),
)


def api(endpoint, path, payload=None):
    body = payload if payload is None or isinstance(payload, bytes) else canonical(payload)
    with request(endpoint + path, body, timeout=20) as response:
        return json.load(response)


@contextmanager
def sample_gpu(out):
    with (out / "gpu-memory.csv").open("w") as stream:
        sampler = subprocess.Popen(
            ["nvidia-smi", "--query-gpu=timestamp,index,memory.used,memory.total",
             "--format=csv,nounits", "--loop-ms=1000"], stdout=stream, stderr=subprocess.STDOUT,
        )
        try:
            yield
        finally:
            sampler.terminate()
            sampler.wait()


def schema_response_format(schema):
    return {"type": "json_schema", "json_schema": {"name": "result", "schema": generation_schema(schema)}}


def ordered_request(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def transact(call, name, messages, schema=None, *, limit=6000, seed=437, cache_prompt=None,
             temperature=0, timeout_seconds=1200, preserve_order=False):
    data = {"messages": messages, "temperature": temperature, "seed": seed, "max_tokens": limit}
    if cache_prompt is not None:
        data["cache_prompt"] = cache_prompt
    if schema is not None:
        data["response_format"] = schema_response_format(schema)
    return transact_request(call, name, data, schema, timeout_seconds=timeout_seconds, preserve_order=preserve_order)


def transact_request(call, name, data, schema, *, timeout_seconds, preserve_order=False):
    """Record the same body passed to template preflight, including any per-call reasoning controls."""
    check_active_request(data["messages"])
    path = call.out / f"{name}.json"
    wire = ordered_request(data) if preserve_order else canonical(data)
    fingerprint = (digest({"model": call.identity, "ordered_request": wire.decode()}) if preserve_order
                   else digest({"model": call.identity, "request": data}))
    if path.exists():
        receipt = read(path)
        if receipt["fingerprint"] != fingerprint:
            raise ValueError(f"{name}: diagnostic request changed")
        return receipt
    save(call.out / f"{name}.input.json", {"model": call.identity, "request": data})
    if preserve_order:
        with (call.out / f"{name}.request-wire.json").open("xb") as stream:
            stream.write(wire)
    started = time.time()
    receipt = {"fingerprint": fingerprint, "started_at": datetime.now(timezone.utc).isoformat(),
               "started_epoch": started}
    try:
        raw = completion(call.endpoint, wire if preserve_order else data, timeout_seconds)
    except (RuntimeError, TimeoutError, OSError) as error:
        receipt.update(status="runtime_error", error=str(error), wall_seconds=time.time() - started)
        save(path, receipt)
        return receipt
    ended = time.time()
    save(call.out / f"{name}.response.json", raw)
    choice = raw["choices"][0]
    message = choice["message"]
    content = message.get("content") or ""
    reasoning = message.get("reasoning_content") or ""
    usage = raw.get("usage") or {}
    reasoning_tokens = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    reasoning_basis = "server" if reasoning_tokens is not None else None
    if reasoning and reasoning_tokens is None:
        try:
            reasoning_tokens = len(api(call.endpoint, "/tokenize", {
                "content": reasoning, "add_special": False,
            })["tokens"])
            reasoning_basis = "retokenized reasoning text"
        except (RuntimeError, TimeoutError, OSError, KeyError):
            pass
    status = "truncated" if choice.get("finish_reason") == "length" else "complete"
    receipt.update(status=status, finished_epoch=ended, wall_seconds=ended - started,
                    usage=usage, reasoning_tokens=reasoning_tokens, reasoning_token_basis=reasoning_basis,
                    reasoning_chars=len(reasoning), final_chars=len(content), finish_reason=choice.get("finish_reason"),
                    server_truncated=bool(raw.get("truncated") or choice.get("truncated")))
    if schema is not None:
        try:
            receipt["parsed"] = validate(schema, json.loads(content))
            receipt["response_contract"] = "pass"
        except ValueError as error:
            receipt.update(response_contract="fail", contract_error=str(error))
    else:
        receipt["response_contract"] = "unconstrained" if content.strip() else "empty"
    save(path, receipt)
    return receipt


def messages_for(bundle, location, sentence):
    packet = focused_packet(bundle, location, sentence)
    context = [text for text in [*packet["preceding_field"], *packet["field"]] if text != packet["claim"]]
    cases = {kind: {key: val for key, val in case.items()
                    if key in {"scenario", "assumptions", "limits", "question"}}
             for kind, case in packet["case"].items()}
    payload = {"teaching_question": packet["question"], "target_claim": packet["claim"],
               "case_setup": cases, "unverified_context_only": context, "evidence": packet["evidence"]}
    return [{"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": canonical(payload).decode()}]


def arm_run(out, root, lease, cases, reasoning):
    out.mkdir(exist_ok=True)
    with sample_gpu(out), Calls.for_tandem(out, root, lease).tandem(
            root, reasoning=reasoning, reasoning_format="deepseek",
            reasoning_budget=3200 if reasoning == "on" else None) as call:
        props = api(call.endpoint, "/props")
        save(out / "runtime.json", {"model": call.identity, "props": props})
        smoke_messages = [{"role": "user", "content":
                           "A vessel starts with 12 litres. Remove one third, then add 3 litres. "
                           "Determine the final volume and give a brief answer."}]
        rendered = api(call.endpoint, "/apply-template", {"messages": smoke_messages})["prompt"]
        save(out / "native-template.json", {"prompt": rendered,
                                            "template_sha256": digest(props.get("chat_template"))})
        smoke = transact(call, "native-smoke", smoke_messages, limit=2000)
        if reasoning == "on":
            off = read(out.parent / "off/native-template.json")
            supported = (digest(props.get("chat_template")) == off["template_sha256"]
                         and rendered != off["prompt"] and "<think>" in rendered
                         and smoke["status"] == "complete" and smoke["reasoning_chars"] > 0
                         and smoke["final_chars"] > 0)
            save(out / "native-capability.json", {"verified": supported, "smoke": smoke})
            if not supported:
                return
        letters = ("A", "B") if reasoning == "off" else ("C", "D")
        for i, messages in enumerate(cases, 1):
            for arm in (letters if i % 2 else tuple(reversed(letters))):
                name = f"{arm}-{i:02d}"
                receipt = transact(call, name, messages, SCHEMA if arm in "AC" else None)
                print(name, receipt["status"], receipt.get("response_contract"),
                      receipt.get("reasoning_tokens"), flush=True)


def extract(out, root, lease):
    check_active_key(read(out / "evaluation-key.json"))
    target = out / "extract"
    target.mkdir(exist_ok=True)
    with sample_gpu(target), Calls.for_tandem(target, root, lease).tandem(root) as call:
        for arm, profile in (("B", "off"), ("D", "on")):
            for file in sorted((out / profile).glob(f"{arm}-*.response.json")):
                original = file.with_name(file.name.removesuffix(".response.json") + ".input.json")
                check_active_request(read(original)["request"]["messages"])
                text = read(file)["choices"][0]["message"].get("content") or ""
                if not text.strip():
                    continue
                messages = [
                    {"role": "system", "content": "Extract only the author's final judgment, governing "
                     "relationship, conditions and rationale from their analysis. Preserve qualifications. "
                     "Do not solve the problem again or change the conclusion. If unclear, use uncertain."},
                    {"role": "user", "content": text},
                ]
                transact(call, file.name.split(".")[0], messages, EXTRACTION, limit=650)


def main():
    parser = ArgumentParser(description=__doc__)
    for option in ("root", "cases", "out"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    parser.add_argument("--native-smoke-only", action="store_true")
    args = parser.parse_args()
    os.environ["BRIEFGEN_TANDEM_CONTEXT"] = "12288"
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        parser.error("select an empty directory to keep archived probes separate")
    manifest = read(args.cases)
    check_manifest(manifest)
    cases, key = [], {}
    for i, (kind, topic, location, sentence) in enumerate(TARGETS, 1):
        bundle = read(args.root / manifest[kind][topic] / "bundle.json")
        cases.append(messages_for(bundle, location, sentence))
        key[str(i)] = {"topic": topic, "kind": kind, "location": location, "sentence": sentence,
                       "bundle_sha256": digest(bundle)}
    save(args.out / "evaluation-key.json", key)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    selected = [] if args.native_smoke_only else cases
    arm_run(args.out / "off", args.root, lease, selected, "off")
    native = args.out / "on"
    try:
        arm_run(native, args.root, lease, selected, "on")
    except (RuntimeError, OSError, ValueError) as error:
        owner_file = args.root / "runtime/tandem/gpu-runtime-owner.json"
        if owner_file.exists():
            owner = read(owner_file)
            if process_identity(owner["pid"]) == owner["process_identity"]:
                raise
        save(native / "native-runtime-error.json", {"error": str(error)})
    if not args.native_smoke_only:
        extract(args.out, args.root, lease)


if __name__ == "__main__":
    main()
