"""Bounded, stateless external reference experiment on the retained historical pair."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import random
import re
import sqlite3
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from briefgen.contracts import canonical, digest, read, save
from scripts.research_benchmark_scope import check_active_request
from scripts.research_holistic import frozen_cases, messages_for


MODEL = "gpt-6.2-astra"
BUDGET = 25_000_000  # USD millionths
OUTPUT_LIMIT = 16_384
INPUT_RESERVE = 10  # cache-write or standard input, whichever is more expensive
OUTPUT_RATE = 40
INPUT_MARGIN = 128


def credential():
    for name in ("OPENAI_API_KEY", "OPENAI_KEY", "OPENAI_API_TOKEN"):
        if key := os.environ.get(name):
            return key.strip()
    env = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True,
                         text=True, timeout=5, check=False)
    for line in env.stdout.splitlines():
        name, _, value = line.partition("=")
        if name in {"OPENAI_API_KEY", "OPENAI_KEY", "OPENAI_API_TOKEN"} and value:
            return value.strip()
    path = Path.home() / ".local/share/opencode/opencode.db"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        keys = {key for integration, value in db.execute("SELECT integration_id,value FROM credential WHERE active")
                if "openai" in str(integration).lower()
                for key in re.findall(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}", str(value))}
    if len(keys) != 1:
        raise ValueError("no unique active OpenAI API credential")
    return keys.pop()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(endpoint, payload, key):
    if isinstance(payload.get("input"), list):
        check_active_request(payload["input"])
    request_data = Request("https://api.openai.com/v1/" + endpoint, data=canonical(payload),
                           headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request_data, timeout=360) as response:
            body = response.read()
            if key.encode() in body:
                raise ValueError("credential unexpectedly present in response")
            return response.headers.get("x-request-id"), json.loads(body)
    except HTTPError as error:
        raise RuntimeError(f"{endpoint}: HTTP {error.code}") from None


def payload_for(messages, limit):
    check_active_request(messages)
    return {"model": MODEL, "input": messages, "reasoning": {"effort": "high"},
            "max_output_tokens": limit, "store": False, "service_tier": "default",
            "truncation": "disabled"}


def final_text(response):
    return "".join(fragment["text"] for item in response.get("output", [])
                   for fragment in item.get("content", []) if fragment["type"] == "output_text"
                   and item.get("phase") != "commentary")


def estimate(tokens, limit):
    return INPUT_RESERVE * (tokens + INPUT_MARGIN) + OUTPUT_RATE * limit


def freeze(root, manifest, archive):
    whole = archive / "holistic-deepseek-ab531a4"
    packets, key = frozen_cases(root, manifest, "02,05,16,28")
    prior = read(whole / "packets.json")
    if packets != {name: prior[name] for name in packets}:
        raise ValueError("regenerated whole-brief packets differ from the archived study")
    revisions = {"28": archive / "focused-history-1205baa/screen"}
    adjusted = archive / "focused-history-c7b6798/screen"
    panel = []
    for name, case in key.items():
        topic = case["topic"]
        if topic not in revisions:
            continue
        messages = messages_for(packets[name])
        source = whole / f"{name}.input.json"
        if source.is_file() and read(source)["request"]["messages"] != messages:
            raise ValueError("regenerated model-facing whole brief differs")
        panel.append((case, "holistic", "whole", messages, source if source.is_file() else whole / "packets.json"))
        base = revisions[topic]
        local, = (label for label, row in read(base / "grading-key.json").items()
                  if row["bundle_sha256"] == case["bundle_sha256"])
        reports = read(base / "task-results.json")[local]
        for task, result in reports.items():
            if result.get("skipped_not_applicable"):
                continue
            directory = adjusted if topic == "28" and task in {"declared_fact_bindings", "prose_bindings"} else base
            source = directory / task / f"{local}.input.json"
            local_messages = read(source)["request"]["messages"]
            packet = json.loads(local_messages[1]["content"])
            original = packets[name]
            for field in ("complete_brief", "original_request", "citation_map", "checked_calculations"):
                if packet[field] != original[field]:
                    raise ValueError("focused capture changed the frozen brief or citation scope")
            panel.append((case, "focused", task, local_messages, source))
    if len(panel) != 14 or sum(row[1] == "holistic" for row in panel) != 2:
        raise ValueError("R1 requires exactly two whole-brief and 12 focused requests")
    random.Random(6201).shuffle(panel)
    jobs, grading = {}, {}
    for i, (case, arm, task, messages, source) in enumerate(panel, 1):
        label = f"r1-{i:02d}"
        jobs[label] = payload_for(messages, OUTPUT_LIMIT)
        grading[label] = {**case, "arm": arm, "task": task, "archive": str(source.relative_to(archive)),
                          "messages_sha256": digest(messages)}
    return jobs, grading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "manifest", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--continue-after-smoke", action="store_true",
                        help="Use an existing smoke receipt only if benchmark submission never began")
    args = parser.parse_args()
    os.umask(0o077)
    jobs, grading = freeze(args.root, read(args.manifest), args.root / "reviewer-v8")
    key = credential()
    if args.continue_after_smoke:
        if (read(args.out / "requests.json") != jobs or read(args.out / "grading-key.json") != grading
                or (args.out / "reservation.json").exists() or any(args.out.glob("*.submitted.json"))):
            raise ValueError("cannot reuse smoke after the frozen requests changed or a panel was reserved")
        smoke_response = read(args.out / "smoke.json")["response"]
    else:
        args.out.mkdir(parents=True, exist_ok=False)
        save(args.out / "grading-key.json", grading)
        save(args.out / "requests.json", jobs)
        smoke = payload_for([{"role": "user", "content": "Reply with only the number: what is 2 + 3?"}], 512)
        smoke_id, smoke_response = request("responses", smoke, key)
        save(args.out / "smoke.json", {"request_id": smoke_id, "response": smoke_response})
    model = smoke_response.get("model", "")
    if (not (model == MODEL or model.startswith(MODEL + "-"))
            or smoke_response.get("status") != "completed" or final_text(smoke_response).strip() != "5"
            or smoke_response.get("reasoning", {}).get("effort") != "high"):
        raise ValueError("Astra access smoke did not verify a completed high-reasoning answer")
    print(f"verified {model} high-reasoning access", flush=True)
    incoming = {}
    for label, payload in jobs.items():
        _, count = request("responses/input_tokens", {k: payload[k] for k in ("model", "input", "reasoning")}, key)
        incoming[label] = count["input_tokens"]
    # Reserve the upper input rate for both generation and token counting,
    # the complete output allowance, per-request input margin, and smoke.
    reserve = 30_000 + sum(estimate(n, OUTPUT_LIMIT) + INPUT_RESERVE * n for n in incoming.values())
    if reserve > BUDGET or max(incoming.values()) > 272_000:
        raise ValueError("R1 panel cannot fit the approved Standard tier budget")
    save(args.out / "reservation.json", {"reserved_microusd": reserve, "limit_microusd": BUDGET,
                                        "counted_input_tokens": incoming, "requested_calls": len(jobs)})
    print(f"reserved ${reserve / 1e6:.2f} for {len(jobs)} first attempts; no retries", flush=True)

    def capture(label):
        started = time.monotonic()
        save(args.out / f"{label}.submitted.json", {"reserved_microusd": estimate(incoming[label], OUTPUT_LIMIT)})
        try:
            request_id, raw = request("responses", jobs[label], key)
        except Exception as error:
            receipt = {"status": "transport_error", "error_type": type(error).__name__}
        else:
            save(args.out / f"{label}.response.json", raw)
            receipt = {"status": raw.get("status"), "request_id": request_id, "model": raw.get("model"),
                       "usage": raw.get("usage") or {}, "scorable": raw.get("status") == "completed"
                       and raw.get("model") == model and raw.get("reasoning", {}).get("effort") == "high"
                       and bool(final_text(raw).strip())
                       and bool((raw.get("usage") or {}).get("output_tokens_details", {}).get("reasoning_tokens"))}
        receipt["wall_seconds"] = round(time.monotonic() - started, 3)
        save(args.out / f"{label}.capture.json", receipt)
        print(label, receipt["status"], flush=True)
        return receipt

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(zip(jobs, pool.map(capture, jobs), strict=True))
    save(args.out / "summary.json", {"captures": results, "attempted": len(results),
                                    "scorable": sum(row.get("scorable", False) for row in results.values())})


if __name__ == "__main__":
    main()
