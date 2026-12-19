"""Recompute Q8 receipt identity and execution from the raw evidence, without starting a server."""
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import METADATA, MODEL, PIN as MODEL_PIN
from scripts.research_q8_capture import LAUNCHER, LIBRARIES, assess, check_render, expected_text
from scripts.research_q8_crossover import REFERENCE
from scripts.research_q8_json_repair import decode
from scripts.research_q8_metrics import optional


def upstream(path):
    if sha(path) != METADATA["tokenizer.json"]:
        raise ValueError("unexpected tokenizer")
    from tokenizers import Tokenizer
    return Tokenizer.from_file(str(path))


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
                or loaded["template_sha256"] != MODEL_PIN["embedded_template_sha256"]
                or loaded["expert_metadata"]["num_experts_per_tok"] != 6
                or loaded["expert_metadata"]["n_shared_experts"] != 1):
            raise ValueError("mapped 1214 shards, dependencies, template or trained routing differ")
        probes = read(folder / "native-probes.json")
        if len(probes) != 3 or probes[0] != probes[2]:
            raise ValueError("native controls are missing or not reversible")
        for index, probe in enumerate(probes):
            check_render(probe["preflight"], probe["request"], index == 1)
    else:
        raise ValueError("unrecognized Q8 checkpoint")
    if not legacy:
        environment = read(folder / "environment.json")
        libs = {Path(k).name: v for k, v in live["libraries"].items()
                if any(s in Path(k).name for s in ("libggml", "libllama", "libcuda", "libcublas", "libmtmd"))}
        if (environment["modified"] or environment["api_usd"] != 0 or digest(libs) != LIBRARIES
                or live["props"]["total_slots"] != 1 or live["props"]["default_generation_settings"]["n_ctx"] != 24576
                or live["arguments"][-len(identity["flags"]):] != identity["flags"]):
            raise ValueError("unexpected checkout, spend, dependencies, flags or slot configuration")
    return identity


def audit_call(folder, label, request, model, *, tokenizer=None, legacy=False, expected=None):
    """Report execution, record syntax and answer identity independently. Do not expose a reasoning trace."""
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
    if legacy:
        if off or digest(expected_text(request, False)) != ready["rendered_sha256"]:
            raise ValueError(f"{label}: archive render differs from the reconstructed request")
    else:
        check_render(ready, request, off, expected)
        result["token_ids_sha256"] = digest(ready["token_ids"])
    if tokenizer:
        ids = tokenizer.encode(expected_text(request, off), add_special_tokens=False).ids
        if len(ids) != ready["rendered_tokens"] or (not legacy and ids != ready["token_ids"]):
            raise ValueError(f"{label}: upstream and runtime tokenization disagree")
        result["upstream_ids_sha256"] = digest(ids)
    result["rendered_sha256"] = ready["rendered_sha256"]
    supplied = read(path("input.json"))
    record = read(path("json"))
    if (supplied != {"model": model, "request": request} or record["fingerprint"] != digest(supplied)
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
            or bool(raw.get("truncated") or choice.get("truncated")) != record["server_truncated"]
            or len(trace) != record["reasoning_chars"] or len(final) != record["final_chars"]
            or abs(record["finished_epoch"] - record["started_epoch"] - record["wall_seconds"]) > 0.001
            or timings.get("prompt_n", usage["prompt_tokens"]) != usage["prompt_tokens"]
            or timings.get("predicted_n", usage["completion_tokens"]) != usage["completion_tokens"]):
        raise ValueError(f"{label}: raw response disagrees with execution record")
    count = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    if count is not None and count != record["reasoning_tokens"]:
        raise ValueError(f"{label}: inconsistent reported reasoning count")
    if tokenizer and trace and record["reasoning_token_basis"] == "retokenized reasoning text":
        if len(tokenizer.encode(trace, add_special_tokens=False).ids) != record["reasoning_tokens"]:
            raise ValueError(f"{label}: upstream reasoning length differs")
    reviewed = assess(record, ready, off, final)
    if model["model"] == MODEL and (reviewed["scorable"] != status["scorable"]
                                     or reviewed["reasoning_state"] != status["reasoning_state"]):
        raise ValueError(f"{label}: recorded execution classification disagrees with replay")
    schema = request.get("response_format", {}).get("json_schema", {}).get("schema")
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
