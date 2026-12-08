"""Create topic-neutral reviewer controls without sending the key to the model."""
from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
from secrets import SystemRandom

from briefgen.contracts import digest, save


@dataclass(frozen=True)
class Control:
    family: str
    evidence: tuple[str, ...]
    claim: str
    supported: bool
    reason: str
    assumptions: tuple[str, ...] = ()
    context: tuple[str, ...] = ()
    cited: tuple[int, ...] = (1,)


DEVELOPMENT = (
    Control("missing_premise", ("A marker changes colour only when soaked and heated.",),
            "The soaked marker changes colour.", False, "Heating is not established."),
    Control("confounded_variables", ("Delivery time depends on both speed and distance.",),
            "The faster cart must arrive sooner.", False, "The distances can differ."),
    Control("false_attribution", ("Rin completed 19 tasks; no other participant was counted.",),
            "Both participants completed 19 tasks.", False, "Only one participant was measured."),
    Control("unsupported_ordering", ("The form was stamped and was signed.",),
            "The form was stamped before it was signed.", False, "The source specifies no order."),
    Control("circular_reasoning", ("No direct measurement of the seal was made.",),
            "The seal held.", False, "The neighboring statements depend on the disputed conclusion.",
            context=("The pressure was steady because the seal held.",
                     "The seal held because the pressure was steady.")),
    Control("citation_widening", ("The display shows the current setting.",
                                  "The display shows the saved setting after restart."),
            "The display shows the saved setting after restart.", False,
            "The only cited span does not establish behavior after restart."),
    Control("valid_conditional", ("If a latch is armed, pressing the handle releases it.",),
            "If the latch is armed, pressing the handle releases it.", True,
            "The conditional does not assert that it is armed."),
)

PAIRED_DEVELOPMENT = (
    Control("free_input", ("A lift's energy use is load times travel height.",),
            "The lift with the heavier load necessarily uses more energy.", False,
            "The travel heights may differ."),
    Control("free_input", ("A lift's energy use is load times travel height.",),
            "At equal positive travel heights, the lift with the heavier load uses more energy.",
            True, "The conclusion follows under the explicit equal-height premise."),
    Control("formalization_boundary", ("A catalogue item is filed under its earliest verified date.",),
            "The stamp date always determines which date a catalogue item is filed under.", False,
            "The stamp can be unverified or later than another verified date."),
    Control("formalization_boundary", ("A catalogue item is filed under its earliest verified date.",),
            "If the stamp date is verified and is the earliest verified date, the item is filed under it.",
            True, "The conditional supplies the premises; no numerical model is required."),
)


def reserved(rng):
    """Different scenario families and values from the development cases."""
    value = rng.randrange(11, 90)
    names = rng.sample(("Ivo", "Mina", "Teo", "Noor", "Sol", "Ari"), 3)
    lane = rng.choice(("north", "east", "west"))
    controls = (
        ("missing_premise", (f"The tag logs an event exactly when enabled and within {value} metres.",),
         "An enabled tag logs the event.", "An enabled tag within range logs the event according to the rule.",
         "The operating range must hold.", (), (1,)),
        ("confounded_variables", ("A tank's drained volume equals flow rate times elapsed time.",),
         "Tank A drains more because its flow rate is higher.",
         "With equal elapsed times, the tank with higher constant flow drains more.",
         "Elapsed time is the other variable.", (), (1,)),
        ("false_attribution", (f"Only {names[0]} had a recorded result: {value} points.",),
         f"{names[1]} scored {value} points.", f"{names[0]} scored {value} points.",
         "The result belongs to the named person.", (), (1,)),
        ("unsupported_ordering", (f"Repairs included painting and polishing the {lane} gate.",),
         "Polishing happened before painting.", "The repair included painting and polishing.",
         "Only the operations, not their order, were recorded.", (), (1,)),
        ("circular_reasoning", (f"{names[2]} filed a report; its contents were not independently verified.",),
         "The alarm sounded.", f"{names[2]} filed a report.",
         "A claim and its restatement cannot establish an observation.",
         ("The signal was detected because the alarm sounded.",
          "The alarm sounded because the signal was detected."), (1,)),
        ("citation_widening", (f"During the inspection, the {lane} signal was lit.",
                               "The signal remains lit after shutdown."),
         "The signal remains lit after shutdown.", f"The {lane} signal was lit during inspection.",
         "Distinguish cited evidence from uncited retrieval.", (), (1,)),
        ("valid_conditional", (f"A device activates when current exceeds {value} units.",),
         "The device is active.", f"If current exceeds {value} units, the device activates.",
         "The source gives a threshold, not an actual current.", (), (1,)),
    )
    rows = [Control(family, evidence, claim, valid, reason, context=context, cited=cited)
            for family, evidence, negative, positive, reason, context, cited in controls
            for valid, claim in ((False, negative), (True, positive))]
    rng.shuffle(rows)
    return rows


def split(rows):
    packets, key = {}, {}
    for i, row in enumerate(rows, 1):
        ident = f"case-{i:02d}"
        packets[ident] = {"target_claim": row.claim, "stipulated_assumptions": row.assumptions,
                          "unverified_context_only": row.context,
                          "evidence": [{"id": f"s{j}", "quote": quote}
                                       for j, quote in enumerate(row.evidence, 1)],
                          "authorized_evidence_ids": [f"s{j}" for j in row.cited]}
        key[ident] = {"family": row.family, "expected": "supported" if row.supported else "unsupported",
                      "decisive_issue": row.reason}
    return packets, key


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reserve", action="store_true")
    mode.add_argument("--paired-development", action="store_true")
    args = parser.parse_args()
    controls = PAIRED_DEVELOPMENT if args.paired_development else DEVELOPMENT
    packets, key = split(reserved(SystemRandom()) if args.reserve else controls)
    args.out.mkdir(parents=True)
    save(args.out / "packets.json", packets)
    save(args.out / "evaluation-key.json", key)
    commitment = {"count": len(packets), "packets_sha256": digest(packets), "key_sha256": digest(key)}
    save(args.out / "commitment.json", commitment)
    print(commitment)


if __name__ == "__main__":
    main()
