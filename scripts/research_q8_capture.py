"""Research-only execution checks for the pinned text-only 1214 stack."""
from pathlib import Path
import json
import re

from briefgen.contracts import canonical, digest, read, save
from briefgen.runtime import sha
from scripts.diagnose_reasoning import api, schema_response_format, transact_request
from scripts.research_benchmark_scope import check_active_request
from scripts.fetch_deepseek_1214 import DIRECTORY, FILES, MODEL, location
from scripts.research_holistic import HEADROOM, complete_capture, utilization
from scripts.research_local_task_transfer import CONTEXT
from scripts.research_q8_final_contracts import COMPLETION, REASONING


LAUNCHER = "3648df016b52b2971fcb8ff1b74843802b8e3016195d3296ea65687b7844b8ea"
LIBRARIES = "5d157752202c405a2f10bbd46b3b98b5de03f809d14ab35a47d7f6b9bfddabf4"
PREFIX = "<｜begin▁of▁sentence｜><｜System｜>"
EFFORT = "Reasoning Effort: {} (range 1-100, the higher the value, the more thorough the reasoning)\n\n"
FORMAT = "\n\n## Response Format:\n\nYou MUST strictly adhere to the following schema to reply:\n"
DISABLE = {"reasoning_effort": "none", "chat_template_kwargs": {"enable_thinking": False}}
EXTRACTION_LIMIT = 8192


def check_loaded(root, call, live, props):
    directory = root / "models" / DIRECTORY
    proc = Path(f"/proc/{call.runtime_pid}")
    libraries = {Path(k).name: v for k, v in live["libraries"].items()
                 if any(t in Path(k).name for t in ("libggml", "libllama", "libcuda", "libcublas", "libmtmd"))}
    if call.identity["runtime_sha256"] != LAUNCHER or digest(libraries) != LIBRARIES:
        raise ValueError("inference libraries or server differ from the post-reboot control")
    mapped = {line.split(maxsplit=5)[5]: int(line.split()[4])
              for line in (proc / "maps").read_text().splitlines() if ".gguf" in line}
    expected = {str(location(directory, row)): location(directory, row).stat().st_ino for row in FILES}
    if mapped != expected:
        raise ValueError("runtime did not map exactly the nine installed GGUF files")
    if props["chat_template"].rstrip("\n") != (directory / "embedded.jinja").read_text().rstrip("\n"):
        raise ValueError("unexpected template served by the live runtime")
    runtime_env = {item.split("=", 1)[0]: item.split("=", 1)[1]
                   for item in (proc / "environ").read_bytes().decode().split("\0")
                   if item.startswith(("LLAMA_MOE_", "LLAMA_ARG_", "GGML_CUDA_"))}
    log = (call.out / "model.log").read_text()
    if (runtime_env != {"LLAMA_MOE_SHARE_TUNE": "0", "LLAMA_MOE_ARENA_RESERVE_MIB": "8192"}
            or not all(name in log for name in ("LLAMA_MOE_CPU=auto", "LLAMA_MOE_PREFILL_CPU=auto"))
            or any("override-kv" in s for s in live["arguments"])):
        raise ValueError("unexpected expert sharing or model metadata override")
    info = read(directory / "inventory.json")
    if digest(info) != read(directory / "verified.json")["inventory_sha256"]:
        raise ValueError("model inventory has changed")
    config = info["text_config"]
    return {"mapped_shards": mapped, "env": runtime_env, "inference_libraries": digest(libraries),
            "token_ids": info["token_ids"], "merges": info["merges"], "tensors": info["counts"],
            "expert_metadata": {k: config[k] for k in ("n_routed_experts", "num_experts_per_tok", "n_shared_experts")},
            "template_sha256": sha(directory / "embedded.jinja")}


def body(messages, *, schema=None, extraction=False, seed=437, effort=50, temperature=1.0):
    check_active_request(messages)
    if effort not in (50, 75) or (extraction and effort != 50):
        raise ValueError("unexpected native reasoning effort")
    if temperature != 1.0 and (temperature != 0.7 or effort != 50 or extraction):
        raise ValueError("temperature intervention requires the original thinking profile")
    if extraction and (schema is None or seed != 437):
        raise ValueError("extraction requires its own fixed seed and schema")
    request = {"messages": messages, "cache_prompt": False, "seed": seed,
               "temperature": 0 if extraction else temperature, "max_tokens": EXTRACTION_LIMIT if extraction else COMPLETION}
    if schema is not None:
        request["response_format"] = schema_response_format(schema)
    if extraction:
        request.update(DISABLE)
    elif effort == 75:
        # Override the pinned server's low default for this request only.
        request["reasoning_effort"] = "high"
    return request


def requested_effort(request, extraction):
    if extraction and all(request.get(k) == v for k, v in DISABLE.items()):
        return None
    if not extraction and "chat_template_kwargs" not in request:
        if "reasoning_effort" not in request:
            return 50
        if request["reasoning_effort"] == "high":
            return 75
    raise ValueError("unexpected reasoning controls")


def expected_text(request, extraction):
    """Official 1214 Jinja for one system message and consecutive plain text user messages."""
    system, *users = request["messages"]
    if system["role"] != "system" or not users or any(row["role"] != "user" for row in users):
        raise ValueError("unsupported research message roles")
    effort = requested_effort(request, extraction)
    prompt = PREFIX + ("" if extraction else EFFORT.format(effort)) + system["content"]
    if "response_format" in request:
        schema = request["response_format"]["json_schema"]["schema"]
        prompt += FORMAT + json.dumps(schema, sort_keys=True, ensure_ascii=False)
    prompt += "<｜User｜>" + "\n\n".join(row["content"] for row in users)
    return prompt + "<｜Assistant｜>" + ("</think>" if extraction else "<think>")


def rendered(call, request, extraction):
    prompt = api(call.endpoint, "/apply-template", request)["prompt"]
    marker = re.match(r"Reasoning Effort: (\d+) \(range 1-100", prompt.removeprefix(PREFIX))
    ids = api(call.endpoint, "/tokenize", {"content": prompt, "add_special": True,
                                         "parse_special": True})["tokens"]
    return {"rendered_sha256": digest(prompt), "rendered_tokens": len(ids), "prompt": prompt,
            "token_ids": ids, "rendered_reasoning_effort": int(marker[1]) if marker else None,
            "effective_context": CONTEXT, "completion_limit": request["max_tokens"],
            "reserved_headroom": CONTEXT - len(ids) - request["max_tokens"]}


def check_render(ready, request, extraction, expected=None):
    if (ready["prompt"] != expected_text(request, extraction)
            or ready["rendered_reasoning_effort"] != requested_effort(request, extraction)
            or ready["rendered_sha256"] != digest(ready["prompt"])):
        raise ValueError("live render differs from native 1214 prompt")
    ids = ready["token_ids"]
    if (ids[:2] != [0, 128799] or ids[-2:] != [128804, 128822 if extraction else 128821]
            or any(token in {0, 1, 128799, 128804, 128821, 128822} for token in ids[2:-2])
            or ids.count(128803) != 1):
        raise ValueError("unexpected control token or reasoning boundary")
    if (len(ids) != ready["rendered_tokens"] or ready["effective_context"] != CONTEXT
            or ready["completion_limit"] != request["max_tokens"]
            or ready["reserved_headroom"] != CONTEXT - len(ids) - request["max_tokens"]
            or ready["reserved_headroom"] < HEADROOM):
        raise ValueError("insufficient room for full prompt and completion")
    if expected and any(ready[k] != v for k, v in expected.items()):
        raise ValueError("matched render or tokenization changed")


def probe_modes(call):
    """Exercise the actual chat parser in both modes without generating a completion."""
    messages = [{"role": "system", "content": "Preserve source text."},
                {"role": "user", "content": "Record: “A.”"}]
    schema = {"type": "object", "properties": {"quote": {"type": "string"}}, "required": ["quote"],
              "additionalProperties": False}
    probes = []
    for off in (False, True, False):
        data = body(messages, schema=schema, extraction=off)
        ready = rendered(call, data, off)
        probes.append({"request": data, "preflight": ready})
        save(call.out / "native-probes.json", probes)
        check_render(ready, data, off)
    if probes[0] != probes[-1]:
        raise ValueError("per-request reasoning control leaked into the subsequent review")


def assess(record, ready, extraction, final):
    usage = record.get("usage", {})
    count = record.get("reasoning_tokens")
    if extraction:
        state = "disabled" if not record.get("reasoning_chars") and count in (None, 0) else "unexpected-trace"
    else:
        state = ("not-reported" if count is None else "zero-reported" if count == 0 else
                 "cap-or-near-cap" if count >= REASONING - 16 else "reported")
    complete = complete_capture(record, ready, MODEL, reasoning_budget=REASONING, require_trace=not extraction)
    scorable = (complete and state == ("disabled" if extraction else "reported")
                and usage.get("prompt_tokens") == ready["rendered_tokens"]
                and (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) == 0
                and bool(final.strip()) and "<think>" not in final and "</think>" not in final)
    return {**record, "scorable": scorable, "reasoning_state": state,
            "native_reasoning_rendered": not extraction,
            "utilization": utilization(record, {k: v for k, v in ready.items() if k not in {"prompt", "token_ids"}},
                                       None if extraction else REASONING)}


def capture(call, label, messages, *, schema=None, seed=437, extraction=False, expected=None, effort=50,
            temperature=1.0):
    """A new on-disk record per call; no fallback, answer reuse or server-side prompt cache."""
    data = body(messages, schema=schema, seed=seed, extraction=extraction, effort=effort, temperature=temperature)
    out = call.out
    if (out / f"{label}.json").exists():
        raise ValueError(f"attempted to reuse {label}")
    with (out / f"{label}.request-wire.json").open("xb") as stream:
        stream.write(canonical(data))
    try:
        ready = rendered(call, data, extraction)
        save(out / f"{label}.preflight.json", ready)
        check_render(ready, data, extraction, expected)
    except (KeyError, ValueError, RuntimeError, OSError) as error:
        status = {"status": "preflight_failure", "error": str(error), "scorable": False}
    else:
        result = transact_request(call, label, data, schema, timeout_seconds=4200)
        final = ""
        if (path := out / f"{label}.response.json").exists():
            final = read(path)["choices"][0]["message"].get("content") or ""
        status = assess(result, ready, extraction, final)
    save(out / f"{label}.verification.json", status)
    print(label, status["status"], status["scorable"], flush=True)
    return status
