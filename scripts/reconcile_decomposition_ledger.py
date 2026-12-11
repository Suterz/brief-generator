"""Release unused Astra output reservations using completed usage receipts."""
import argparse
import fcntl
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_openai_baseline import BUDGET, INPUT_RESERVE, OUTPUT_RATE, estimate
from scripts.research_openai_r1 import MODEL


def reconcile(ledger_path, folder):
    reservation = read(folder / "reservation.json")
    counts = reservation["counted"]
    requests = read(folder / "requests.json")
    captures = read(folder / "summary.json")["captures"]
    if set(counts) != set(requests) or set(counts) != set(captures):
        raise ValueError("receipt inventory differs from the reserved batch")
    generation_bound = 0
    for label, payload in requests.items():
        count, maximum = counts[label], payload["max_output_tokens"]
        request_bound = estimate(count, maximum)
        submission = read(folder / f"{label}.submitted.json")
        if submission["reserved_microusd"] != request_bound or payload["model"] != MODEL:
            raise ValueError("submission differs from its allowed reservation")
        response = folder / f"{label}.response.json"
        if not response.is_file():
            generation_bound += request_bound
            continue
        raw = read(response)
        usage = raw.get("usage") or {}
        if (raw.get("model") != MODEL or raw.get("status") not in {"completed", "incomplete"}
                or not usage or usage != captures[label]["usage"]):
            generation_bound += request_bound
            continue
        inputs, outputs = usage["input_tokens"], usage["output_tokens"]
        measured_bound = INPUT_RESERVE * inputs + OUTPUT_RATE * outputs
        if not (0 < inputs and 0 <= outputs <= maximum and measured_bound <= request_bound):
            raise ValueError("metering falls outside the reserved allowance")
        generation_bound += measured_bound
    count_bound = INPUT_RESERVE * sum(counts.values())
    new_bound = count_bound + generation_bound
    ceiling = count_bound + sum(estimate(counts[label], payload["max_output_tokens"])
                                for label, payload in requests.items())
    if ceiling != reservation["reserved_microusd"] or new_bound > ceiling:
        raise ValueError("reservation accounting does not reconcile")
    with ledger_path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ledger = read(ledger_path)
        entry = ledger["runs"][str(folder.resolve())]
        if ledger["budget_microusd"] != BUDGET:
            raise ValueError("incorrect campaign approval")
        if entry["phase"] == "settled" and entry["reserved_microusd"] == new_bound:
            return
        if entry["phase"] != "submitting" or entry["reserved_microusd"] != ceiling:
            raise ValueError("the live reservation differs from the receipt")
        entry.update(phase="settled", reserved_microusd=new_bound, original_reservation_microusd=ceiling,
                     generation_bound_microusd=generation_bound, input_count_bound_microusd=count_bound)
        save(ledger_path, ledger)
    print(f"{folder}: retained ${new_bound / 1e6:.6f} of ${ceiling / 1e6:.6f} reservation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("receipts", type=Path, nargs="+")
    args = parser.parse_args()
    for folder in args.receipts:
        reconcile(args.ledger, folder)


if __name__ == "__main__":
    main()
