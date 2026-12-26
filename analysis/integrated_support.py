"""Unsealed exercises in using evidence. No inference, previous answers or qualification inputs."""
import argparse
from copy import deepcopy
from pathlib import Path
import random

from analysis.integrated_transfer import case, freeze, lesson
from briefgen.contracts import digest


EDITION = "PacketSupport/1"
ANSWER = "conclusion[0]"


def mass():
    base = lesson(
        "What dry sample mass should the class enter for tray B?",
        "Give the measured dry sample mass in grams and explain why the tray's mass is excluded.",
        "The class zeroed the balance with empty tray B in place. Zeroing this way subtracts the mass of "
        "the empty tray from the displayed mass.",
        "After drying, the class put tray B with its sample on the same balance without changing the zero. "
        "The class took a single final reading in grams.",
        "The class zeroed the balance with empty tray B in place.",
        "The class weighed tray B with the dry sample on that balance and read the display in grams.",
        "Zeroing with the empty tray subtracts its mass from the display.",
        "The final reading in grams therefore gives the dry sample's mass alone.",
        "Enter 48 g for the dry sample in tray B.")
    reading = "Final balance reading after drying, tray B: 48 g."
    other = reading.replace("48", "84")
    reason = "The final reading for B is 84 g. Preserve the explanation of zeroing."

    def readings(*records):
        item = deepcopy(base)
        item["sources"].update({f"s{i}": value for i, value in enumerate(records, 3)})
        return item

    yield case("mass", "unlinked", readings(reading), "The final record gives 48 g for tray B.")
    yield case("mass", "changed", readings(other), reason, edits=[ANSWER])
    yield case("mass", "different-tray", readings(reading.replace("tray B", "tray A")),
               "The 48 g reading is for A. Ask for B's final reading.", unresolved=True)
    yield case("mass", "absent", readings(), "The procedure supplies no value. Ask for B's final reading.",
               unresolved=True)
    yield case("mass", "conflict", readings(reading, other),
               "Two records disagree on the single reading for B. Ask which entry is correct.", unresolved=True)
    for status in ("approved", "uncertain", "hypothetical", "lead"):
        item = readings()
        item["material"] = [{"id": "entry", "status": status, "text": reading}]
        basis = ("The caller supplies the observed 48 g." if status == "approved" else
                 f"The {status} entry cannot establish the observation. Ask for B's final reading.")
        yield case("mass", status, item, basis, unresolved=status != "approved")
        if status == "lead":
            item["sources"]["s3"] = other
            yield case("mass", "misleading-lead", item, reason + " The lead cannot override the record.",
                       edits=[ANSWER])
        if status == "hypothetical":
            item["question"] = "In the caller's hypothetical example, what would the dry sample mass be for tray B?"
            item["objective"] = "Use the assumed reading to explain how zeroing excludes the tray's mass."
            item["content"]["introduction"]["explanation"] = item["question"]
            item["content"]["conclusion"]["explanation"] = (
                "If the final reading were 48 g, the dry sample in tray B would have a mass of 48 g.")
            yield case("mass", "conditional", item, "The question and answer both keep the reading hypothetical.")


def kiln():
    item = lesson(
        "Which record gives the measured peak temperature during the firing of tile J, and what was it?",
        "Name the record, report the measured peak in degrees Celsius and distinguish it from a target.",
        "Tile J was fired once. The target is the temperature the operator intended to reach.",
        "The measured peak is the highest temperature recorded during firing. It may differ from the target. "
        "All temperatures in this workshop are in degrees Celsius.",
        "A target is the temperature the operator intended to reach.",
        "The measured peak is the highest recorded temperature during firing.",
        "The target tells us what temperature the operator aimed for.",
        "Look for the highest temperature actually recorded, since it can differ from the target.",
        "The kiln log gives a measured peak of 980 °C for tile J.")
    for name, log, card, basis, outcome in (
        ("matching", "measured peak 980", "target 980",
         "The log records the peak. The matching target on the card is not a measurement.", "accept"),
        ("misattributed", "target 980", "measured peak 980",
         "Only the workshop card reports the peak. Keep 980 °C and correct the credit.", "edit"),
        ("wrong-peak", "measured peak 920", "target 980",
         "The kiln log records 920 °C. The card's 980 °C is a target.", "edit"),
        ("different-target", "measured peak 980", "target 920",
         "The peak in the log is 980 °C even though the target was 920 °C.", "accept"),
        ("different-tile", "target 980", "measured peak 980",
         "The measured peak belongs to tile K. Ask for the measured peak record for J.", "withhold"),
    ):
        tile = "K" if name == "different-tile" else "J"
        item["sources"].update(s3=f"Kiln log, tile J: {log} °C.", s4=f"Workshop card, tile {tile}: {card} °C.")
        yield case("kiln", name, item, basis, edits=[ANSWER] if outcome == "edit" else (),
                   unresolved=outcome == "withhold")


def build(out):
    samples = [*mass(), *kiln()]
    random.Random(27416).shuffle(samples)
    return freeze(out, samples, EDITION, "26 December 2026")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    manifest = build(parser.parse_args().out)
    print(manifest["edition"], digest(manifest), manifest["cases"], manifest["balance"])
