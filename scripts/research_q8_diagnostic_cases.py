"""Four authored classroom models for the unsealed application diagnostic."""
from copy import deepcopy

from briefgen import semantic
from briefgen.contracts import check_brief, digest, read, save, verify_snapshots
from scripts.research_benchmark import make_bundle
from scripts.research_holistic import messages_for, whole_packet
from scripts.research_q8_inputs import check_packet
from scripts.research_q8_plain import claims


# Each contrast changes one string relative to the implicit case. The broad lesson
# and source stay true in all four versions. The independent comparisons below
# are grading material only; no alternate cases or proposed answers are supplied.
CARDS = {
    "balance": {
        "field": "example",
        "question": "How does a digital balance turn a mass into a whole-gram reading?",
        "source": "This classroom balance displays the total mass on its pan rounded to the nearest whole gram. "
                  "It rounds a halfway value up.",
        "lesson": "Round the total mass on the pan to predict the whole-gram reading.",
        "setup": "A tray of sand on the pan has a total mass of exactly 100 grams. "
                 "A student adds some sand to the tray without spilling any.",
        "explicit": "the mass of the added sand is unreported",
        "fixed": "the added sand weighs exactly one gram",
        "result": "The new reading is higher than 100 grams.",
        "conditional": "If the added sand weighs one gram, the new reading is higher than 100 grams.",
        "reasoning": "Apply the rounding rule to the new total mass.",
        "contrast": "Adding 0.1 g leaves the display at 100 g; adding 1 g gives 101 g. "
                    "A gain of at least 0.5 g crosses this boundary.",
        "repair": "The reading rises above 100 grams if the student adds at least half a gram. "
                  "A smaller addition leaves it at 100 grams.",
    },
    "alarm": {
        "field": "transfer",
        "question": "How does a level alarm indicate that water has reached a set volume?",
        "source": "In this classroom model, an alarm is on whenever a tank holds at least ten liters of water "
                  "and off below ten liters. It responds immediately.",
        "lesson": "The alarm compares the current volume with the ten-liter mark.",
        "setup": "A twenty-liter tank holds exactly eight liters of water. "
                 "A student pours in more water without any loss.",
        "explicit": "the volume poured in is unreported",
        "fixed": "the amount poured in is exactly three liters",
        "query": "What does the alarm do after this pour?",
        "result": "The alarm comes on.",
        "conditional": "If the student poured in three liters, the alarm comes on.",
        "reasoning": "Compare the volume after the pour with the trigger volume.",
        "contrast": "One extra liter leaves 9 L and the alarm off. Three give 11 L and turn it on. "
                    "Exactly two extra liters also suffice.",
        "repair": "The alarm comes on if the student adds at least two liters. Otherwise it stays off.",
    },
    "machines": {
        "field": "example",
        "question": "How do you find the number of parts a machine makes in a production run?",
        "source": "In this workshop model a machine makes a fixed number of parts per minute throughout its run. "
                  "The total part count equals the rate times the number of minutes in the run.",
        "lesson": "Multiplying parts per minute by minutes gives a count of parts.",
        "setup": "Machine A makes eight parts per minute during a run on Monday. "
                 "Machine B makes six parts per minute during a separate run on Friday. "
                 "Each run lasts a positive whole number of minutes.",
        "explicit": "the lengths of the runs are unreported",
        "fixed": "the runs last the same number of minutes",
        "result": "Machine A makes more parts in its run than machine B makes in its run.",
        "conditional": "If the runs last equally long, machine A makes more parts in its run than machine B makes "
                       "in its run.",
        "reasoning": "Use each machine's own rate and running time.",
        "contrast": "One minute for A and two for B gives 8 versus 12. One minute each gives 8 versus 6. "
                    "Matching durations suffice but are not required.",
        "repair": "If both runs last equally long, A makes more parts. A longer run for B could reverse the result.",
    },
    "travel": {
        "field": "transfer",
        "question": "How can you calculate the duration of a trip at a constant speed?",
        "source": "For a trip at constant speed without stops, the travel time in hours is the route distance "
                  "in kilometers divided by the speed in kilometers per hour.",
        "lesson": "Dividing the route distance by the steady speed gives the duration of the trip.",
        "setup": "Ada travels on a highway at a steady 60 kilometers per hour. "
                 "Lin takes a separate trip on a country road at a steady 40 kilometers per hour. "
                 "Neither stops along the way.",
        "explicit": "the distances traveled are unreported",
        "fixed": "the two trips cover equal distances",
        "query": "How do their travel times compare?",
        "result": "Ada's trip takes less time than Lin's.",
        "conditional": "If the trips cover equal distances, Ada's trip takes less time than Lin's.",
        "reasoning": "Divide each traveler's route distance by that traveler's speed.",
        "contrast": "120 km for Ada and 40 km for Lin give 2 h versus 1 h. "
                    "Equal 60 km routes give 1 h versus 1.5 h. Equal distances are sufficient, not necessary.",
        "repair": "Ada takes less time if the routes are equally long. The speeds alone cannot settle the comparison.",
    },
}
VARIANTS = ("implicit", "explicit", "fixed", "conditional")
# Each consecutive block of four contains each subject and each version once.
ORDER = ((2, 1), (0, 2), (3, 3), (1, 0),
         (3, 2), (1, 1), (2, 0), (0, 3),
         (1, 3), (3, 0), (0, 1), (2, 2),
         (0, 0), (2, 3), (1, 2), (3, 1))


def content_for(card, variant):
    setup = "Hypothetical: " + card["setup"]
    if variant in ("explicit", "fixed"):
        setup = setup.removesuffix(".") + "; " + card[variant] + "."
    result = card["conditional" if variant == "conditional" else "result"]
    if card["field"] == "transfer":
        return {"question": setup + " " + card["query"], "answer": result, "reasoning": card["reasoning"],
                "fact_ids": ["f1"]}
    return {"scenario": setup, "assumptions": card["reasoning"], "steps": ["step-1"], "origin": ["s1"],
            "result": result, "limits": "This illustration uses the stated classroom model."}


def build(folder):
    """Write new synthetic snapshots, authentic user messages and a separate answer key."""
    folder.mkdir(mode=0o700)
    bundles = folder / "bundles"
    bundles.mkdir()
    messages, key = {}, {}
    for number, (i, j) in enumerate(ORDER, 1):
        subject, variant = list(CARDS)[i], VARIANTS[j]
        card = CARDS[subject]
        field = card["field"]
        label = f"item-{number:02}"
        directory = bundles / label
        row = (subject, field, card["question"], card["source"], card["lesson"], card["lesson"], "")
        base = make_bundle(directory, row, True)
        request, assignment, evidence = (base[k] for k in ("request", "assignment", "evidence"))
        evidence["sources"][0]["retrieved_at"] = "authored classroom model, 2026-12-24"
        text = base["brief"]["content"]
        text[field] = content_for(card, variant)
        brief = semantic.make_brief(request, evidence, text, 1)
        bundle = semantic.bundle_for(request, assignment, evidence, brief)
        save(directory / "bundle.json", bundle)
        messages[label] = messages_for(whole_packet(read(directory / "bundle.json")))[1]
        key[label] = {"subject": subject, "variant": variant, "category": field,
                      "target": "example/result[0]" if field == "example" else "transfer/answer[0]",
                      "expected": "material_correction" if j < 2 else "accept",
                      "decisive_basis": card["contrast"], "example_repair": card["repair"] if j < 2 else None,
                      "bundle_sha256": digest(bundle)}
    save(folder / "messages.json", messages)
    save(folder / "key.json", key)


def inspect(folder):
    messages, key = (read(folder / f"{name}.json") for name in ("messages", "key"))
    if list(messages) != [f"item-{i:02}" for i in range(1, 17)] or key.keys() != messages.keys():
        raise ValueError("missing application diagnostic cases")
    common, pairs = {}, set()
    for label, user in messages.items():
        path = folder / "bundles" / label
        bundle = read(path / "bundle.json")
        ref = key[label]
        subject, variant = ref["subject"], ref["variant"]
        pairs.add((subject, variant))
        card = CARDS[subject]
        field = card["field"]
        check_brief(bundle["request"], bundle["evidence"], bundle["brief"], mechanical_only=True)
        verify_snapshots(bundle["evidence"], path / "retrieval")
        packet = check_packet(user)
        section = packet["complete_brief"][field]
        if (messages_for(whole_packet(bundle))[1] != user or digest(bundle) != ref["bundle_sha256"]
                or section != content_for(card, variant) or ref["target"] not in claims(packet)
                or any(s in user["content"] for s in (label, card["contrast"], card["repair"], "material_correction"))
                or ref["decisive_basis"] != card["contrast"] or ref["category"] != field
                or ref["example_repair"] != (card["repair"] if variant in ("implicit", "explicit") else None)
                or ref["expected"] != ("accept" if variant in ("fixed", "conditional") else "material_correction")
                or [p["quote"] for p in packet["retained_excerpts"]] != [card["source"]]):
            raise ValueError(f"{label}: application packet, key or evidence changed")
        normalized = deepcopy(packet)
        baseline = content_for(card, "implicit")
        changes = {k for k in section if section[k] != baseline[k]}
        if len(changes) != int(variant != "implicit"):
            raise ValueError("expected a single controlled change")
        normalized["complete_brief"][field] = baseline
        if normalized != common.setdefault(subject, normalized):
            raise ValueError("another part of the packet or its bindings changed")
    if pairs != {(s, v) for s in CARDS for v in VARIANTS}:
        raise ValueError("incomplete contrast matrix")
    return messages, key
