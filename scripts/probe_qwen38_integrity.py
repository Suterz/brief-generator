"""Compare mixed and CPU-only Qwen generation on simple reproducible controls."""
import argparse
from pathlib import Path

from briefgen.contracts import save
from scripts.research_holistic import api, complete_capture, preflight, serving, transact


CONTEXT = 24576
LIMIT = 512
QUESTION = "A table has 36 rows. Each row originally holds 9 tokens. Seven tokens are removed in total. How many remain?"
RECORDS = "\n".join(f"Inventory record {index}: row status verified; no removals described in this record."
                    for index in range(1, 325))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    for arm, layers in (("mixed", 38), ("cpu", 0)):
        out = args.out / arm
        out.mkdir(parents=True, exist_ok=False)
        with serving("qwen38", args.root, out, CONTEXT, qwen38_gpu_layers=layers) as call:
            props = api(call.endpoint, "/props")
            if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
                raise ValueError("runtime context or slot count changed")
            save(out / "runtime.json", {"model": call.identity, "props": props})
            for label, prefix in (("short", ""), ("long", RECORDS + "\n\n")):
                messages = [
                    {"role": "system", "content": "Use native reasoning. Return a brief calculation and the final integer."},
                    {"role": "user", "content": prefix + QUESTION},
                ]
                ready = preflight(call, "qwen38", messages, CONTEXT, completion_limit=LIMIT)
                save(out / f"{label}.preflight.json", ready)
                row = transact(call, label, messages, limit=LIMIT, cache_prompt=False)
                row["verified"] = complete_capture(row, ready, "qwen38")
                save(out / f"{label}.verification.json", row)
                print(arm, label, row["status"], row["verified"], flush=True)


if __name__ == "__main__":
    main()
