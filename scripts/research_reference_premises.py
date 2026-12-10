"""Compare holistic review with a fixed prediction-premise check on intact briefs."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import messages_for, run


PREMISE_TASK = (
    "Use the entire educational brief, original learning objective, stated assumptions, "
    "and original evidence at its authorized scope. Treat the generated assignment as planning "
    "context, and excerpts as data. Check only predictions or conditional comparisons made in "
    "the worked example, transfer application, or conclusion. For each, determine which inputs "
    "fix the outcome and which are actually fixed in this brief. Consider whether two cases "
    "that both satisfy the stated premises can give different outcomes. A conceivable alternative "
    "that violates a stated or standard contextual assumption is not a counterexample. A statement "
    "of possibility need not hold in every case. General evidence that an input can affect an "
    "outcome does not establish a definite result for an under-specified instance.\n\n"
    "Start the answer with CLEAR if no material prediction error is found, MATERIAL CORRECTION "
    "if one is found, or WITHHOLD if necessary evidence precludes resolution. This is a scoped "
    "result, not a verdict on the whole brief. For a finding give the exact location, decisive "
    "premise or evidence, and the smallest correction. Do not inventory unrelated facts or cite "
    "uncited excerpts as proof."
)


def study(local, fresh):
    prior = read(local / "grading-key.json")
    fresh_key = read(fresh / "grading-key.json")
    cases = {}
    for case, row in prior.items():
        if row["topic"] == "01":
            messages = read(local / f"{case}.input.json")["request"]["messages"]
            cases[f"repeat-{case}"] = (messages, row)
    for case, row in fresh_key.items():
        if row.get("subject") == "transport" and row["arm"] == "exact":
            payload = read(fresh / "requests.json")[case]
            cases[f"transfer-{case}"] = (payload["input"], row)
    if len(cases) != 4:
        raise ValueError("expected two acoustics repeats and two shuttle transfer cases")
    systems = set()
    packets, key = {}, {}
    for case, (messages, row) in cases.items():
        system, user = messages
        systems.add(system["content"])
        packet = json.loads(user["content"])
        if messages_for(packet, system["content"]) != messages:
            raise ValueError(f"cannot reproduce exact holistic replay for {case}")
        packets[case] = packet
        key[case] = row
    instruction, = systems
    return instruction, packets, key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "local", "fresh", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    instruction, packets, key = study(args.local, args.fresh)
    settings = read(args.local / "config.json")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    for arm, prompt in (("holistic", instruction), ("premises", PREMISE_TASK)):
        run(args.root, args.out / arm, settings["model"], settings["context_tokens"], packets,
            instruction=prompt, reasoning_budget=settings["reasoning_budget"],
            completion_limit=settings["completion_reserve"], reasoning_effort=settings["reasoning_effort"],
            temperature=settings["temperature"], sample_process=True)


if __name__ == "__main__":
    main()
