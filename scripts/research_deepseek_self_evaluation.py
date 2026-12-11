"""Capture unhinted reconsideration before a separate answer-informed diagnosis."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import api, complete_capture, preflight, serving, transact, utilization


RECONSIDER = (
    "Independently reconsider your preceding review using the original instructions and complete brief, "
    "including its stated premises and cited evidence. Say whether the original decision should stand. "
    "Explain any decisive claim and the evidence that actually supports it, and give the smallest correction "
    "if needed. If accepting, explain why the strongest plausible objection does not warrant a correction. "
    "Start with the same verdict heading as required in the original instructions."
)
DISCLOSE = (
    "An independent evidence check found one material defect. The 440 Hz worked example specifies the added "
    "harmonics' frequencies without supplying their relative amplitudes. If those components are too weak "
    "to hear, their presence does not establish that the second tone sounds brighter or buzzier. The cited "
    "source links brightness to the strength of high-frequency components. Does that make your original "
    "ACCEPT decision incorrect? Explain by referring to the exact brief, stated assumptions and excerpts; "
    "disagree if the brief already fixes the missing condition. Give a sufficient minimal repair if needed. "
    "Explain whether specific reviewer instructions could have contributed and distinguish that from an "
    "alternative explanation. Suggest one change that could independently catch similar errors, and what "
    "would falsify its benefit on fresh matched cases. Do not claim knowledge of hidden causes."
)


def original_case(reference):
    key = read(reference / "grading-key.json")
    label, = (case for case, row in key.items() if row["topic"] == "01" and row["variant"] == "flawed")
    messages = read(reference / f"{label}.input.json")["request"]["messages"]
    raw = read(reference / f"{label}.response.json")
    original = raw["choices"][0]["message"]["content"]
    if [row["role"] for row in messages] != ["system", "user"] or not original.startswith("ACCEPT"):
        raise ValueError("expected the original erroneous holistic acceptance")
    if not read(reference / "metrics.json")[label]["scorable"]:
        raise ValueError("the original response has no verified completion")
    return messages + [{"role": "assistant", "content": original}], label, digest(raw)


def capture(call, label, messages, settings):
    context, limit = settings["context_tokens"], settings["completion_reserve"]
    effort, budget = settings["reasoning_effort"], settings["reasoning_budget"]
    ready = preflight(call, "deepseek", messages, context,
                      completion_limit=limit, reasoning_effort=effort)
    save(call.out / f"{label}.preflight.json", ready)
    result = transact(call, label, messages, limit=limit, cache_prompt=False,
                      temperature=settings["temperature"])
    row = {**result, "scorable": complete_capture(result, ready, "deepseek", reasoning_budget=budget),
           "utilization": utilization(result, ready, budget)}
    save(call.out / f"{label}.verification.json", row)
    print(label, row["status"], row["scorable"], flush=True)
    return row["scorable"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "reference", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    base, label, raw_hash = original_case(args.reference)
    settings = read(args.reference / "config.json")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "study.json", {"source": str(args.reference), "case": label,
                                  "original_raw_sha256": raw_hash, "settings": settings})
    with serving("deepseek", args.root, args.out, settings["context_tokens"],
                 reasoning_budget=settings["reasoning_budget"],
                 reasoning_effort=settings["reasoning_effort"]) as call:
        props = read(args.reference / "runtime.json")
        if call.identity != props["model"]:
            raise ValueError("the self-evaluation runtime/weights differ from the original")
        live = api(call.endpoint, "/props")
        if (live["total_slots"], live["default_generation_settings"]["n_ctx"]) != (1, settings["context_tokens"]):
            raise ValueError("native context differs from the original")
        save(args.out / "runtime.json", {"model": call.identity, "props": live})
        unhinted = base + [{"role": "user", "content": RECONSIDER}]
        if not capture(call, "unhinted", unhinted, settings):
            raise RuntimeError("unhinted capture did not verify; no answer was disclosed")
        # The follow-up is constructed only after the unhinted response is on disk.
        raw = read(args.out / "unhinted.response.json")
        content = raw["choices"][0]["message"]["content"]
        informed = unhinted + [{"role": "assistant", "content": content}, {"role": "user", "content": DISCLOSE}]
        capture(call, "informed", informed, settings)


if __name__ == "__main__":
    main()
