"""New authored contrasts for an ordinary method versus a universal claim or an observed event."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
from random import Random

from analysis.integrated_transfer import case, freeze, lesson
from briefgen.contracts import digest


EDITION = "PacketScopeContrast/1"
LOCATION = "conclusion[0]"


def contrasts(topic, record, universal, event, confirmed_record):
    """Isolate a wording change in one pair and an evidence change in the other."""
    yield case(topic, "ordinary", record, "The conclusion describes the documented demonstration.")
    changed = deepcopy(record)
    changed["content"]["conclusion"]["explanation"] = universal
    yield case(topic, "universal", changed, "The stated rule for every run contradicts the shared case.",
               edits=[LOCATION])
    changed = deepcopy(record)
    changed["content"]["conclusion"]["explanation"] = event
    yield case(topic, "unobserved", changed, "Shared equipment does not establish a single operation.",
               edits=[LOCATION])
    changed["sources"]["s2"] = confirmed_record
    yield case(topic, "observed", changed, "The separate trial record explicitly confirms the single operation.")


def printing():
    record = lesson(
        "How were the colors aligned in the gallery demonstration, and what does the workshop record establish?",
        "Explain how the demonstrated method aligned the colors and distinguish it from the separate workshop trial.",
        "Gallery demonstration: The printer cut a separate block for each color. The same marks on each block "
        "positioned the same sheet. Each block was inked and impressed separately.",
        "Workshop trial: The printer used one block for two colors whose carved areas were well separated. "
        "The log does not record how many impressions were used to transfer those colors.",
        "The gallery printer cut separate blocks and transferred the colors in successive impressions.",
        "In the workshop trial the printer used one block for two separated colors.",
        "Using the same guide marks for each gallery block lined up the impressions on one sheet.",
        "The workshop printer used a different arrangement: two separated colors shared a block.",
        "The colors were printed from separate blocks, using the same guide marks to line them up.")
    yield from contrasts(
        "printing", record,
        "Every multiblock print uses a different block for every color, and the gallery marks lined up the colors.",
        "The two colors in the workshop trial transferred in one impression, and the gallery marks lined up the colors.",
        "Workshop trial: The printer used one block for two colors whose carved areas were well separated. "
        "The printer inked both areas before making a single impression that transferred both colors.")


def shelving():
    record = lesson(
        "How were books sorted on the return desk demonstration, and what does the separate cart trial establish?",
        "Explain how students sorted the returns in the demonstration and distinguish it from the cart trial.",
        "Return desk demonstration: One cart was used for each shelf section. Students sorted books by "
        "the shelf section on each label and wheeled each cart separately to that section.",
        "Cart trial: Students used one cart for two shelf sections, with the two stacks separated. "
        "The note does not record whether the cart made one trip or two.",
        "In the demonstration, each shelf section's books went on a separate cart.",
        "In the cart trial, books for two shelf sections used the same cart.",
        "The labels let students pick the cart for each shelf section and send each cart to its destination.",
        "The cart trial used one cart for returns to two sections, with the stacks kept apart.",
        "The students used a different cart for each shelf section, sorting the books by their labels.")
    yield from contrasts(
        "shelving", record,
        "In every return operation, books for different shelf sections use different carts, and the labels guided sorting.",
        "In the cart trial books for both sections travelled in a single trip, and the labels guided sorting.",
        "Cart trial: Students used one cart for two shelf sections, with the two stacks separated. "
        "The note records one trip in which both stacks stayed on the cart until it reached their sections.")


def build(out):
    samples = [*printing(), *shelving()]
    Random(91521).shuffle(samples)
    return freeze(out, samples, EDITION, "26 December 2026")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    manifest = build(parser.parse_args().out)
    print(manifest["edition"], digest(manifest), manifest["cases"], manifest["balance"])
