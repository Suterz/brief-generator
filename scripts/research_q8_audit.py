"""Recompute Q8 receipt identity and execution from the raw evidence, without starting a server."""
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts.diagnose_reasoning import ordered_request
from scripts.research_benchmark_scope import check_active_request
from scripts.fetch_deepseek_1214 import METADATA, MODEL, PIN as MODEL_PIN
from scripts.research_q8_capture import LAUNCHER, LIBRARIES, assess, body, check_render, expected_text
from scripts.research_q8_crossover import REFERENCE, SAMPLERS
from scripts.research_q8_json_repair import decode
from scripts.research_q8_metrics import optional


def upstream(path):
    if sha(path) != METADATA["tokenizer.json"]:
        raise ValueError("unexpected tokenizer")
    from tokenizers import Tokenizer
    return Tokenizer.from_file(str(path))


def check_profile(live):
    """Check the recorded arguments against the protocol independently of the caller's own flags."""
    props, args = live["props"], live["arguments"]
    settings = props["default_generation_settings"]
    params = {k: settings["params"].get(k) for k in SAMPLERS}
    if digest(params) != "4370b1b980a7fe2d74fc09a32f96b1a68dc47293c11e234367d40ab267e9ede3":
        raise ValueError("sampler defaults differ from the post-maintenance reference")
    model = live["model"]
    name = "embedded.jinja" if model["model"] == MODEL else "original-iq2-template.jinja"
    template = Path(props["model_path"]).parent / name
    flags = ["-t", "8", "-cmoe", "--moe-cache-mib", "4096", "--reasoning", "on", "--reasoning-format",
             "deepseek", "--reasoning-budget", "12000", "--chat-template-file", str(template), "--no-warmup",
             "-ngl", "40", "--chat-template-kwargs", '{"reasoning_effort": "low"}']
    if (model["context_tokens"] != 24576 or model["flags"] != flags or "moe_cpu_shares" in model
            or len(args) != 14 + len(flags) or not args[6].isdecimal()
            or args[1:] != ["-m", props["model_path"], "--host", "127.0.0.1", "--port", args[6], "-c", "24576",
                            "-ngl", "99", "-np", "1", "--jinja", *flags]):
        raise ValueError("expected the pinned single-slot local reviewer configuration")


def read_session(folder, model, *, legacy=False):
    live = read(folder / "runtime.json")
    identity = live["model"]
    if identity["model"] != model or identity["runtime_sha256"] != LAUNCHER:
        raise ValueError("runtime identity or checkpoint mismatch")
    if model == "deepseek-q8":
        if digest(identity) != REFERENCE:
            raise ValueError("unexpected 1017 profile")
    elif model == MODEL:
        if any(identity[key] != value for key, value in MODEL_PIN.items()):
            raise ValueError("1214 package does not match the pinned inventory")
        loaded = read(folder / "loaded.json")
        pins = {Path(row["path"]).name for row in MODEL_PIN["files"]}
        mapped = loaded["mapped_shards"]
        if (len(mapped) != len(pins) or {Path(name).name for name in mapped} != pins
                or loaded["inference_libraries"] != LIBRARIES
                or loaded["env"] != {"LLAMA_MOE_SHARE_TUNE": "0", "LLAMA_MOE_ARENA_RESERVE_MIB": "8192"}
                or loaded["template_sha256"] != MODEL_PIN["embedded_template_sha256"]
                or loaded["expert_metadata"]["num_experts_per_tok"] != 6
                or loaded["expert_metadata"]["n_shared_experts"] != 1):
            raise ValueError("mapped 1214 shards, dependencies, template or trained routing differ")
        probes = read(folder / "native-probes.json")
        if len(probes) != 3 or probes[0] != probes[2]:
            raise ValueError("native controls are missing or not reversible")
        for index, probe in enumerate(probes):
            on = probes[0]["request"]
            if probe["request"] != body(on["messages"], schema=on["response_format"]["json_schema"]["schema"],
                                        extraction=index == 1):
                raise ValueError("unexpected changes between native rendering controls")
            check_render(probe["preflight"], probe["request"], index == 1)
    else:
        raise ValueError("unrecognized Q8 checkpoint")
    if not legacy:
        check_profile(live)
        environment = read(folder / "environment.json")
        libs = {Path(k).name: v for k, v in live["libraries"].items()
                if any(s in Path(k).name for s in ("libggml", "libllama", "libcuda", "libcublas", "libmtmd"))}
        if (environment["modified"] or environment["api_usd"] != 0 or environment["jsonschema"] != "4.25.1"
                or digest(libs) != LIBRARIES
                or live["props"]["total_slots"] != 1 or live["props"]["default_generation_settings"]["n_ctx"] != 24576
                or live["arguments"][-len(identity["flags"]):] != identity["flags"]):
            raise ValueError("unexpected checkout, spend, dependencies, flags or slot configuration")
    return identity


def ordered_control(path, request, model):
    """The pre-migration order experiment hashed raw JSON. Only its reference schema is a matched repeat."""
    data = read(path)
    wire = path.read_bytes()
    schema = data.get("response_format", {}).get("json_schema", {}).get("schema")
    if (model["model"] != "deepseek-q8" or wire != ordered_request(data) or canonical(data) != canonical(request)
            or schema is None or ordered_request(schema) != canonical(schema)):
        raise ValueError("historical control requires the same request and exact reference schema order")
    return digest({"model": model, "ordered_request": wire.decode()})


def completion_counts(tokenizer, raw, *, schema, thinking):
    """Compare usage with the DeepSeek parser's usual framing. Re-encoding cannot recover sampled IDs."""
    message = raw["choices"][0]["message"]
    final = message.get("content") or ""
    trace = message.get("reasoning_content") or ""

    def count(text):
        return len(tokenizer.encode(text, add_special_tokens=False).ids) if text else 0

    # In chat mode the prompt already ends in </think>. Tandem strips the JSON fences in schema mode.
    text = "```json\n" + final + "\n```" if schema else final
    framed = ("</think>" if thinking else "") + text + "<｜end▁of▁sentence｜>"
    answer, reasoning, output = count(final), count(trace), count(framed)
    generated = raw["usage"]["completion_tokens"]
    return {"thinking": thinking, "schema": schema, "final": answer, "reasoning": reasoning,
            "framing": output - answer, "reported": generated, "difference": generated - output - reasoning}


def audit_call(folder, label, request, model, *, tokenizer=None, legacy=False, expected=None):
    """Report execution, record syntax and answer identity independently. Do not expose a reasoning trace."""
    check_active_request(request["messages"])

    def path(suffix):
        return folder / f"{label}.{suffix}"
    status = read(path("verification.json"))
    wire = canonical(request)
    if not legacy and path("request-wire.json").read_bytes() != wire:
        raise ValueError(f"{label}: altered or different wire body")
    result = {"execution": False, "status": status["status"], "contract": None, "request_sha256": digest(request),
              "model_sha256": digest(model), "verification_sha256": sha(path("verification.json")),
              "response_sha256": None, "final_sha256": None, "token_ids_sha256": None}
    if status["status"] == "preflight_failure":
        if status["scorable"] or any(path(k).exists() for k in ("input.json", "response.json", "json")):
            raise ValueError(f"{label}: alleged preflight failure with a generation")
        return result
    off = request.get("chat_template_kwargs", {}).get("enable_thinking") is False
    ready = read(path("preflight.json"))
    ordered = legacy and path("request-wire.json").is_file()
    full_render = not legacy or ordered or "token_ids" in ready or "prompt" in ready
    if not full_render:
        if off or digest(expected_text(request, False)) != ready["rendered_sha256"]:
            raise ValueError(f"{label}: archive render differs from the reconstructed request")
    else:
        check_render(ready, request, off, expected)
        result["token_ids_sha256"] = digest(ready["token_ids"])
    if tokenizer:
        ids = tokenizer.encode(expected_text(request, off), add_special_tokens=False).ids
        if len(ids) != ready["rendered_tokens"] or (full_render and ids != ready["token_ids"]):
            raise ValueError(f"{label}: upstream and runtime tokenization disagree")
        result["upstream_ids_sha256"] = digest(ids)
    result["rendered_sha256"] = ready["rendered_sha256"]
    supplied = read(path("input.json"))
    record = read(path("json"))
    fingerprint = ordered_control(path("request-wire.json"), request, model) if ordered else digest(supplied)
    if (supplied != {"model": model, "request": request} or record["fingerprint"] != fingerprint
            or any(status.get(k) != v for k, v in record.items())):
        raise ValueError(f"{label}: request, model, fingerprint or verification mismatch")
    raw = optional(path("response.json"))
    if status["status"] == "runtime_error" and not raw and not status["scorable"]:
        return result
    if len(raw["choices"]) != 1:
        raise ValueError(f"{label}: expected one response")
    choice = raw["choices"][0]
    message = choice["message"]
    final = message.get("content") or ""
    trace = message.get("reasoning_content") or ""
    usage = raw["usage"]
    timings = raw.get("timings", {})
    if (record["usage"] != usage or choice["finish_reason"] != record["finish_reason"]
            or (model["model"] == MODEL and "files" in model
                and Path(raw.get("model", "")).name != Path(MODEL_PIN["files"][0]["path"]).name)
            or bool(raw.get("truncated") or choice.get("truncated")) != record["server_truncated"]
            or len(trace) != record["reasoning_chars"] or len(final) != record["final_chars"]
            or abs(record["finished_epoch"] - record["started_epoch"] - record["wall_seconds"]) > 0.001
            or timings.get("prompt_n", usage["prompt_tokens"]) != usage["prompt_tokens"]
            or timings.get("predicted_n", usage["completion_tokens"]) != usage["completion_tokens"]):
        raise ValueError(f"{label}: raw response disagrees with execution record")
    count = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    if count is not None and count != record["reasoning_tokens"]:
        raise ValueError(f"{label}: inconsistent reported reasoning count")
    schema = request.get("response_format", {}).get("json_schema", {}).get("schema")
    if tokenizer and not legacy:
        result["completion_counts"] = completion_counts(tokenizer, raw, schema=schema is not None, thinking=not off)
    if tokenizer and trace and record["reasoning_token_basis"] == "retokenized reasoning text":
        traced = (len(tokenizer.encode(trace, add_special_tokens=False).ids) if legacy
                  else result["completion_counts"]["reasoning"])
        if traced != record["reasoning_tokens"]:
            raise ValueError(f"{label}: upstream reasoning length differs")
    reviewed = assess(record, ready, off, final)
    if model["model"] == MODEL and (reviewed["scorable"] != status["scorable"]
                                     or reviewed["reasoning_state"] != status["reasoning_state"]):
        raise ValueError(f"{label}: recorded execution classification disagrees with replay")
    result["contract"] = "unconstrained"
    if schema is not None:
        try:
            decode(final, schema)
        except ValueError:
            result["contract"] = "fail"
        else:
            result["contract"] = "pass"
    result.update(execution=bool(status["scorable"] and reviewed["scorable"] and not timings.get("cache_n")),
                  reasoning_state=reviewed["reasoning_state"], response_sha256=sha(path("response.json")),
                  final_sha256=digest(final), reasoning_sha256=digest(trace) if trace else None,
                  raw_id=raw.get("id"))
    return result


def check_sequence(metrics, calls):
    """Check the precise attempted workload against its observed execution order and call identities."""
    if calls.keys() != metrics["requests"].keys() or not calls:
        raise ValueError("missing or extra attempts")
    ids, end = set(), 0
    for label, check in calls.items():
        measurement = metrics["requests"][label]
        if (check["request_sha256"] != measurement["request_sha256"]
                or check["response_sha256"] != measurement["artifacts"].get(".response.json")
                or check["verification_sha256"] != measurement["artifacts"].get(".verification.json")):
            raise ValueError(f"{label}: request or response changed during replay")
        if check["response_sha256"] is not None:
            identifier = check["raw_id"]
            if not identifier or identifier in ids:
                raise ValueError("missing or repeated completion identity")
            ids.add(identifier)
        if measurement["started"] is not None:
            if measurement["started"] < end or measurement["ended"] < measurement["started"]:
                raise ValueError("unexpected call order or overlapping executions")
            end = measurement["ended"]
    return ids
