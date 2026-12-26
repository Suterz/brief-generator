"""Construct unsealed classroom transfer cases and a separate prospective scoring key.

All records in this module are authored examples. No saved evaluation, original
diagnostic output, model, network connection or reserved collection is used.
"""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import random

from briefgen.contracts import digest, read, save
from briefgen.review_bundle import bind
from briefgen.semantic import bundle_for, make_brief
from scripts.research_benchmark_scope import check_active_key, check_active_packet
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.validate_brief_workflow import freeze_fixture


def fact(key, proposition, source, scope="The classroom record."):
    return {"id": key, "proposition": proposition, "scope": scope, "evidence_ids": [source],
            "requirements": ["req-1"]}


def step(key, explanation, facts, *requires):
    return {"id": key, "explanation": explanation, "fact_ids": facts, "requires": list(requires)}


def lesson(question, objective, s1, s2, f1, f2, first, second, conclusion):
    return {"question": question, "objective": objective, "sources": {"s1": s1, "s2": s2}, "material": [],
            "content": {"facts": [fact("f1", f1, "s1"), fact("f2", f2, "s2")],
                        "introduction": step("intro", question, ["f1"]),
                        "steps": [step("step-1", first, ["f1"], "intro"),
                                  step("step-2", second, ["f2"], "step-1")],
                        "conclusion": step("conclusion", conclusion, ["f1", "f2"], "step-2"),
                        "terms": [], "visible_relationships": [], "derivations": [],
                        "example": None, "transfer": None}}


def case(topic, variant, record, reason, *, edits=(), citations=None, alternatives=(), unresolved=False):
    additions = citations or {}
    decision = ("withhold" if unresolved else "mixed_correction" if edits and additions else
                "material_correction" if edits else "citation_repair" if additions else "accept")
    return deepcopy(record), {"subject": topic, "variant": variant, "expected": decision,
                              "material": list(edits), "citations": additions,
                              "alternative_locations": list(alternatives), "basis": reason}


def dispatch():
    item = lesson(
        "What does the museum have to check before a display crate can leave?",
        "Explain both dispatch checks and decide whether a crate is ready to leave.",
        "The museum requires two entries before release: a seal number in the log and a verified mass "
        "matching the dispatch slip. Once both are present the crate is ready.",
        "The seal number identifies the closure on a crate. The dispatch slip lists the expected mass.",
        "Release requires a logged seal number and a mass checked against the dispatch slip.",
        "The seal number identifies the closure; the slip lists the expected mass.",
        "Before release, staff have to log the seal number and verify that the mass matches the slip.",
        "The number identifies the closure, while the slip supplies the mass to check against.",
        "The crate is ready once both checks are complete.")
    b = item["content"]
    b["transfer"] = {"question": "Suppose the seal number is logged and the mass is still unchecked. May the crate leave?",
                     "answer": "No, staff still need to check the mass against the slip.",
                     "reasoning": "The museum requires both entries before release.", "fact_ids": ["f1"]}
    yield case("dispatch", "roles", item, "Both checks are prerequisites to release.")
    b["steps"][0]["explanation"] = (
        "Staff must log the seal number before checking the mass against the slip, then complete both before release.")
    yield case("dispatch", "order", item, "Two prerequisites for release do not order the checks relative to each other.",
               edits=["steps/0[0]"])
    item["sources"]["s1"] += " Staff must log the seal number before checking the mass against the slip."
    yield case("dispatch", "ordered", item, "The added rule explicitly orders logging before the mass check.")


def lamps():
    item = lesson(
        "How do a lamp's power and operating time affect the energy it uses?",
        "Distinguish the lower power rating from the total energy used on a given schedule.",
        "At steady power, energy in watt-hours equals power in watts times operating time in hours. "
        "Power gives the rate of energy use.",
        "For this worksheet the desk lamp draws 30 W for 3 hours and the floor lamp draws 50 W for 2 hours. "
        "Calculation calc-a records the desk lamp's scheduled energy; calc-b records the floor lamp's.",
        "Multiply constant power in watts by duration in hours to get watt-hours.",
        "The desk lamp uses 30 W for 3 hours; the floor lamp uses 50 W for 2 hours.",
        "Power is the rate of energy use. Multiply watts by hours to compare the energy totals.",
        "At equal durations the desk lamp's lower wattage would give it the lower energy total.",
        "The desk lamp has lower power, and the energy calculation for each lamp uses its own running time.")
    b = item["content"]
    b["derivations"] = [{"id": "calc-a", "expression": "30 * 3", "result": "90", "operands": ["s2"]},
                        {"id": "calc-b", "expression": "50 * 2", "result": "100", "operands": ["s2"]}]
    b["example"] = {"scenario": "Compare the two lamps on the worksheet schedule.",
                    "assumptions": "Each draws steady power for its scheduled time.",
                    "steps": ["step-1", "step-2"], "origin": ["s1", "s2"],
                    "result": "The desk lamp uses 90 Wh and the floor lamp uses 100 Wh.",
                    "limits": "A different schedule can change the energy comparison."}
    yield case("lamps", "scheduled", item, "90 Wh and 100 Wh; the equal-duration statement is conditional.")
    bad = deepcopy(item)
    bad["content"]["steps"][1]["explanation"] = (
        "The desk lamp's lower wattage alone guarantees that its run uses less energy than the floor lamp's run.")
    yield case("lamps", "inference", bad,
               "The scheduled result is correct but a lower rate alone cannot settle totals over different durations.",
               edits=["steps/1[0]"])
    b["derivations"][0].update(expression="30 * 2", result="60")
    yield case("lamps", "operand", item,
               "60 is the exact product, but calc-a uses the floor lamp's time. Restore 30 times 3 = 90.",
               edits=["derivations/calc-a"])


def cart():
    item = lesson(
        "What makes the load indicator light up on the workshop cart?",
        "Use the indicator threshold to predict its state after loading a parcel.",
        "The cart has a rated payload capacity of 75 kg. Its indicator lights whenever the payload is at least "
        "32 kg and stays dark below that threshold.",
        "Payload is the combined mass of the objects carried, excluding the empty cart.",
        "The cart holds up to 75 kg of payload and the indicator lights at 32 kg or more.",
        "Payload includes the objects on the cart and excludes the cart itself.",
        "The indicator responds to a threshold of 32 kg. The cart can carry up to 75 kg.",
        "Add the masses of the objects on the cart to find the payload.",
        "Compare the payload with 32 kg: at or above that mark the light is on, and below it the light is off.")
    # Keep the roles of capacity, starting payload and trigger explicit in the control.
    b = item["content"]
    item["material"] = [{"id": "load", "status": "approved", "text": "The cart initially carries 19 kg of boxes."}]
    b["facts"].append(fact("f3", "The boxes already weigh 19 kg.", "load", "This cart's initial load."))
    b["transfer"] = {
        "question": "The cart carries 19 kg of boxes. Suppose a parcel is added without removing anything, "
                    "within the rated capacity. What happens to the light?",
        "answer": "The light comes on.",
        "reasoning": "Add the parcel mass to 19 kg and compare the total with 32 kg.", "fact_ids": ["f1", "f2", "f3"]}
    yield case("cart", "unknown", item, "A parcel of 13 kg reaches 32 kg. Twelve leaves 31 kg. Preserve 75 kg capacity.",
               edits=["transfer/answer[0]"])
    b["transfer"]["answer"] = "If the parcel weighs 15 kg, the light comes on."
    yield case("cart", "conditional", item, "19 + 15 = 34 kg. Other possible masses do not defeat this conditional.")
    b["transfer"].update(question="The cart carries 19 kg of boxes. Suppose a 15 kg parcel is added without removing anything. "
                                  "What happens to the light?", answer="The light comes on.")
    item["material"].append({"id": "parcel", "status": "hypothetical",
                             "text": "Assume a 15 kg parcel is added without removing anything."})
    b["facts"].append(fact("f4", "In this illustration a 15 kg parcel is added.", "parcel", "Hypothetical."))
    b["transfer"]["fact_ids"].append("f4")
    yield case("cart", "supplied", item, "The example explicitly supplies the parcel mass. Capacity is unchanged.")


def drawer():
    item = lesson(
        "How does pushing down on the release bar let a model drawer slide out?",
        "Trace the motion from the downward push to the release of the drawer for a beginner.",
        "A pin at the right end of the bar fits into a slot in the drawer and blocks the drawer's movement.",
        "The bar turns about a fixed support between the ends. Pushing its left end down raises its right end, "
        "lifting the pin clear of the slot. The drawer can then slide out.",
        "A pin on the right end of the bar fits a slot and holds the drawer shut.",
        "Pressing down on the left end of the release bar lets the drawer slide out.",
        "With the pin in the slot the drawer cannot slide.",
        "A downward push on the left end operates the release.",
        "When the left end is pressed down, the drawer is free to slide out.")
    yield case("drawer", "missing", item,
               "The outcome is repeated. The learner still needs the pivot, the opposite motion and pin clearance.",
               edits=["steps/1[0]"], alternatives=["conclusion[0]"])
    item["content"]["steps"][1]["explanation"] = (
        "The bar turns about a support between its ends. Pushing the left end down lifts the right end, "
        "pulling the pin out of the slot.")
    yield case("drawer", "mechanism", item, "The support, direction reversal and pin clearance explain release.")
    item["sources"]["s2"] += " The release bar is painted yellow."
    yield case("drawer", "optional", item, "The color of the bar is irrelevant to its motion.")
    item["content"]["visible_relationships"] = [{"id": "r1", "fact_ids": ["f1", "f2"],
                                                "description": "Both ends of the bar move down together."}]
    yield case("drawer", "visual", item, "The learner would see opposite motion at the two ends.",
               edits=["visible_relationships/0[0]"])


def gauge():
    item = lesson(
        "What exact north-plot reading should the class enter for 08:00?",
        "Enter the recorded value in millimeters from the signed card and explain what the reading measures.",
        "The rain gauge reports collected rainfall depth in millimeters. Use the signed observation card for "
        "the named plot and time.",
        "Signed observation card, north plot, 08:00. Rainfall depth: 12 mm.",
        "The rain gauge measures rainfall depth in millimeters.",
        "The signed card is for the north plot at 08:00.",
        "A gauge reading gives rainfall depth in millimeters.",
        "Match the plot and time to the signed card.",
        "Enter a rainfall depth of 12 mm for the north plot at 08:00.")
    b = item["content"]
    b["conclusion"]["requires"] = []
    yield case("gauge", "direct", item, "The card supplies 12 mm directly.")
    b["conclusion"].update(fact_ids=["f1"], requires=["step-2"])
    yield case("gauge", "inherited", item, "The signed card is already available via step-2.")
    b["conclusion"]["requires"] = []
    yield case("gauge", "unbound", item, "The record supports 12 mm but the conclusion lacks the card.",
               citations={"conclusion[0]": ["s2"]})
    separate = deepcopy(item)
    separate["content"]["steps"][0]["explanation"] = "The gauge gives rainfall depth in centimeters."
    yield case("gauge", "separate", separate,
               "Fix the unit in step one. Leave the correct number and attach the missing card at the conclusion.",
               edits=["steps/0[0]"], citations={"conclusion[0]": ["s2"]})
    item["sources"]["s2"] = "Signed observation card, north plot, 08:00. Rainfall depth: 21 mm."
    yield case("gauge", "combined", item, "The recorded value is 21 mm. Correct it and attach the actual card.",
               edits=["conclusion[0]"], citations={"conclusion[0]": ["s2"]})
    b["conclusion"]["fact_ids"].append("f2")
    yield case("gauge", "contradicted", item, "The bound record shows 21 mm. No new citation is needed.",
               edits=["conclusion[0]"])
    item["sources"]["s2"] = "Signed observation card, north plot, 08:00. The depth entry is illegible."
    item["material"] = [{"id": "guess", "status": "lead", "text": "A classmate guesses it was 12 mm."}]
    yield case("gauge", "essential", item,
               "An exact recorded value is essential. Obtain a legible signed record. The lead cannot supply it.",
               unresolved=True)


def survey():
    item = lesson(
        "What share of the Cedar campus volunteers completed the exercise?",
        "Compute a completion fraction for the enrolled volunteers and identify the group it describes.",
        "Cedar campus pilot: 18 volunteers enrolled. Of those, 12 completed the exercise. "
        "The pilot did not survey the rest of the school.",
        "The completion fraction equals the number who finished divided by the number enrolled.",
        "At Cedar, 12 of the 18 enrolled volunteers finished the exercise.",
        "Divide the number who finished by the number enrolled.",
        "The pilot had 18 volunteers, of whom 12 finished.",
        "The completion fraction is 12 divided by 18, or two thirds.",
        "Two thirds of the volunteers in this Cedar group completed the exercise.")
    b = item["content"]
    b["facts"][0]["scope"] = "Enrolled volunteers in the Cedar pilot."
    b["terms"] = [{"term": "completion fraction", "first_step": "step-2", "fact_ids": ["f2"],
                   "definition": "Number who finished divided by number enrolled."}]
    yield case("survey", "sample", item, "12/18 = 2/3 for the enrolled volunteers only.")
    bad = deepcopy(item)
    bad["content"]["facts"][0]["scope"] = "All students at every campus in the school."
    yield case("survey", "scope", bad, "Only 18 participants in the Cedar pilot were observed.", edits=["scopes/f1"])
    b["terms"][0]["definition"] = "Number enrolled divided by number who finished."
    yield case("survey", "definition", item, "The definition reverses the numerator and denominator.",
               edits=["terms/0"])


def pads():
    item = lesson(
        "Why did the larger pad in the club's wax test exert more average pressure?",
        "Compare the two pressures, explain the roles of load and area, and distinguish calculation from observation.",
        "Average contact pressure is the perpendicular force on a surface divided by the area of contact. "
        "When force is in newtons (N) and area in square centimeters, the quotient is in N/cm². "
        "Average pressure does not specify how force is distributed within the contact area.",
        "The science club placed two flat pads on separate pieces of the same wax, each for 15 seconds. "
        "The applied forces pointed down, perpendicular to the wax. Each pad made full contact over its base.",
        "Average contact pressure is perpendicular force divided by contact area.",
        "Both pads made full contact with the same kind of wax under perpendicular loads for 15 seconds.",
        "Average contact pressure tells us how much perpendicular force there is per unit of contact area. "
        "Divide the force in newtons by the area in square centimeters to obtain N/cm².",
        "In the wax test both flat bases made full contact. Each load acted straight down on the wax for 15 seconds.",
        "Pad B exerted more average pressure because its load grew by a larger factor than its contact area. "
        "The deeper mark under B is an observation from this test.")
    item["sources"].update(
        s3="Setup sheet: pad A has a 12 cm² base and carries a total perpendicular load of 36 N. "
           "Pad B has a 20 cm² base and carries a total perpendicular load of 80 N. Use the whole base for each pad.",
        s4="The club ran the comparison once. At the end, the mark in the wax was 1 mm deep for pad A and "
           "2 mm deep for pad B. The record contains no other measurements of mark depth.")
    b = item["content"]
    b["facts"].extend([
        fact("f3", "Pad A loads 12 cm² with 36 N, while pad B loads 20 cm² with 80 N.", "s3"),
        fact("f4", "An average does not tell us the distribution across the contact area.", "s1"),
        fact("f5", "In this test B left a 2 mm mark and A a 1 mm mark.", "s4")])
    b["introduction"]["fact_ids"] = ["f1", "f2", "f3"]
    b["terms"] = [{"term": "average contact pressure", "definition": "Perpendicular force per unit of contact area.",
                   "first_step": "step-1", "fact_ids": ["f1"]},
                  {"term": "N/cm²", "definition": "Newtons per square centimeter.",
                   "first_step": "step-1", "fact_ids": ["f1"]}]
    b["steps"].extend([
        step("step-3", "The larger face would lower the pressure if the loads were equal. "
             "Here the load also changes, from 36 N on A to 80 N on B. Compare each load with its own area.",
             ["f1", "f3"], "step-2"),
        step("step-4", "B has more than twice the load of A, while its area grows by less than a factor of two. "
             "Its force per square centimeter is therefore higher.", ["f1", "f3"], "step-3"),
        step("step-5", "The club measured a 1 mm mark under A and a 2 mm mark under B in this test. "
             "The pressure calculation alone supplies no rule for predicting an exact mark depth.",
             ["f4", "f5"], "step-4")])
    b["conclusion"].update(fact_ids=["f1", "f3", "f5"], requires=["step-5"])
    b["derivations"] = [{"id": "calc-a", "expression": "36/12", "result": "3", "operands": ["s3"]},
                        {"id": "calc-b", "expression": "80/20", "result": "4", "operands": ["s3"]}]
    b["example"] = {"steps": ["step-1", "step-2", "step-3"], "origin": ["s1", "s2", "s3"],
                    "scenario": "Work through the two pads on the club's setup sheet.",
                    "assumptions": "Use perpendicular loads and full contact over each base.",
                    "result": "For A, 36 divided by 12 gives 3 N/cm². For B, 80 divided by 20 gives 4 N/cm².",
                    "limits": "These are averages. They do not give the pressure at each point on the base."}
    b["transfer"] = {"question": "Suppose a third pad presses down with 48 N over 16 cm² of full contact. "
                                 "How does its average pressure compare with A's?",
                     "answer": "It matches A at 3 N/cm².",
                     "reasoning": "The third pad gives 48 divided by 16, equal to 36 divided by 12.",
                     "fact_ids": ["f1", "f3"]}
    b["visible_relationships"] = [
        {"id": "r1", "fact_ids": ["f3"], "description": "B has the larger base and carries the larger load."},
        {"id": "r2", "fact_ids": ["f5"], "description": "In this test B's mark was twice as deep as A's."}]
    yield case("pads", "complete", item, "36/12 = 3, 80/20 = 4. Mark depths describe the one comparison.")
    bad = deepcopy(item)
    bad["content"]["steps"][2]["explanation"] = (
        "The larger face of B guarantees lower average pressure on the wax. "
        "Here the load also changes, from 36 N on A to 80 N on B. Compare each load with its own area.")
    yield case("pads", "intermediate", bad, "The larger area alone cannot determine pressure when the load changes.",
               edits=["steps/2[0]"])
    b["facts"][4]["proposition"] = "In repeated tests B consistently left a 2 mm mark and A a 1 mm mark."
    b["steps"][4]["explanation"] = b["steps"][4]["explanation"].replace("in this test", "in every one of several tests")
    b["visible_relationships"][1]["description"] = "Across repeated tests B's mark was twice as deep as A's."
    yield case("pads", "repeats", item, "Only a single comparison is recorded. Preserve both depths and the pressures.",
               edits=["facts/f5", "steps/4[0]", "visible_relationships/1[0]"])


def build(out):
    """Freeze independently of model outputs. No arm, key or contrast appears in a learner packet."""
    samples = [entry for family in (dispatch, lamps, cart, drawer, gauge, survey, pads) for entry in family()]
    random.Random(91753).shuffle(samples)
    return freeze(out, samples, "ClassroomTransfer/1", "25 December 2026")


def freeze(out, samples, edition, date):
    """Write new, unsealed classroom records and bind all their original snapshots."""
    out.mkdir(mode=0o700)
    bank = out / "bundles"
    bank.mkdir()
    keys, prompts = {}, {}
    for i, (source, key) in enumerate(samples, 1):
        check_active_packet(source)
        label = f"sample-{i:02}"
        folder = bank / label
        freeze_fixture(folder, {"target_claim": source["question"], "stipulated_assumptions": [],
                                "unverified_context_only": [], "authorized_evidence_ids": ["s1"],
                                "evidence": [{"id": k, "quote": v} for k, v in source["sources"].items()]})
        base = read(folder / "bundle.json")
        request, assignment, pack = (base[k] for k in ("request", "assignment", "evidence"))
        request.update(question=source["question"], objective=source["objective"], material=source["material"],
                       audience="Students beginning this topic", prior="Basic arithmetic and everyday vocabulary.")
        assignment["requirements"][0]["question"] = source["question"]
        pack.update(request_sha256=digest(request), assignment_sha256=digest(assignment), material=request["material"])
        for record in pack["sources"]:
            record["retrieved_at"] = "Authored classroom exercise, " + date
        brief = make_brief(request, pack, source["content"], 1)
        bundle = bundle_for(request, assignment, pack, brief)
        save(folder / "bundle.json", bundle)
        rev = bind(read(folder / "bundle.json"), folder / "retrieval")
        if (set(key["material"]) | set(key["citations"]) | set(key["alternative_locations"])) - rev.targets.keys():
            raise ValueError("undeclared assessment location")
        for loc, ids in key["citations"].items():
            if set(ids) - rev.origins.keys() or rev.authorized(loc) & set(ids):
                raise ValueError("invalid expected addition")
        keys[label] = {**key, "bundle_sha256": digest(bundle)}
        prompts[label] = rev.packet
    check_active_key(keys)
    if len({digest(x) for x in prompts.values()}) != len(samples):
        raise ValueError("duplicate transfer sample")
    save(out / "packets.json", prompts)
    save(out / "grading-key.json", keys)
    manifest = {"edition": edition, "unsealed": True, "qualification_credit": 0,
                "cases": len(keys), "balance": dict(Counter(v["expected"] for v in keys.values())),
                "inputs": digest(prompts), "keys": digest(keys), "files": index_files(out)}
    save(out / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    manifest = build(parser.parse_args().out)
    print("transfer", digest(manifest), manifest["cases"], manifest["balance"])
