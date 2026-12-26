"""Deterministic checks for explicitly worded input/return energy examples.

This is a narrow contradiction check. It does not infer entities, semantic
equivalence, or experimental conditions from unresolved prose.
"""
from fractions import Fraction
import re

from .contracts import calculation_slots

FLOW = {
    "takes in": "input", "receives": "input", "uses": "input",
    "returns": "return", "delivers": "return", "discharges": "return",
}
VALUE = r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>MWh|kWh|Wh)\b"
VERB = "|".join(FLOW)
BOUND_READING = re.compile(
    rf"\b(?P<entity>[a-z][a-z0-9-]*(?:\s+[a-z0-9-]+)?)\s+(?P<role>{VERB})\s+"
    rf"{VALUE}(?:\s*(?:,|\band\b)\s*(?P<other_role>{VERB})\s+"
    r"(?P<other_value>\d+(?:\.\d+)?)\s*(?P<other_unit>MWh|kWh|Wh)\b)?",
    re.I,
)
SCALE = {"wh": 1, "kwh": 1000, "mwh": 1000000}
ORDINALS = {"first", "second", "third", "fourth", "fifth", "sixth"}
ROUND_TRIP_RULE = re.compile(
    r"\b(?:round.trip efficiency|RTE)\s+is\s+the ratio of\s+(?:net )?energy"
    r"[^.]{0,180}\bdischarg(?:ed|e)\b[^.]{0,150}\bto\s+(?:the )?(?:net )?energy"
    r"[^.]{0,140}\bused to charge\b",
    re.I,
)


def readings(text):
    for match in BOUND_READING.finditer(text):
        entity = match["entity"].casefold()
        if entity.split()[0] in {"a", "an", "the", "if", "and"}:
            entity = entity.split()[-1]
        if entity in {"it", "which", "that", "then", "battery", "system"}:
            continue
        for prefix in ("", "other_"):
            if match[prefix + "role"]:
                unit = match[prefix + "unit"]
                value = Fraction(match[prefix + "value"])
                yield {
                    "entity": entity, "role": FLOW[match[prefix + "role"].casefold()],
                    "value": match[prefix + "value"], "unit": unit,
                    "watt_hours": value * SCALE[unit.casefold()],
                    "span": list(match.span(prefix + "value")),
                }


def verify_roles(text, cited):
    """Compare only independently resolved roles for the same explicit entity."""
    known = {}
    for source in cited:
        for row in readings(source):
            known.setdefault((row["entity"], row["role"]), set()).add(row["watt_hours"])
    entities = {entity for entity, _ in known}
    for row in readings(text):
        expected = known.get((row["entity"], row["role"]), set())
        if len(expected) == 1 and row["watt_hours"] not in expected:
            raise ValueError(f"{row['entity']} {row['role']} contradicts the cited reading")
        if row["entity"] not in entities and entities and row["watt_hours"] in {
                value for values in known.values() for value in values}:
            # Only flag an entirely different entity with an explicit name of
            # the same form; shortened references still need semantic review.
            head, _, name = row["entity"].partition(" ")
            label = re.fullmatch(r"[a-z]|\d+", name)
            same_kind = any(
                (label and re.fullmatch(rf"{re.escape(head)} (?:[a-z]|\d+)", entity))
                or (head in ORDINALS and entity.split()[0] in ORDINALS and entity.endswith(" " + name))
                for entity in entities
            )
            if same_kind:
                raise ValueError(f"{row['entity']} is not the entity with this cited reading")


def round_trip_derivations(packet):
    """Calculate explicit same-case energy pairs only when the rule is retrieved."""
    rule = next((p for p in packet["passages"] if ROUND_TRIP_RULE.search(p["quote"])), None)
    if rule is None:
        return [], []
    slots = calculation_slots(packet)
    derivations, examples = [], []
    for material in packet["request"]["material"]:
        if material["status"] not in {"approved", "hypothetical"}:
            continue
        entities = {}
        for row in readings(material["text"]):
            roles = entities.setdefault(row["entity"], {})
            roles.setdefault(row["role"], []).append(row)
        for entity, roles in entities.items():
            inputs, returns = roles.get("input", []), roles.get("return", [])
            if len(inputs) != 1 or len(returns) != 1:
                continue
            supplied, returned = inputs[0], returns[0]
            if not supplied["watt_hours"]:
                raise ValueError(f"{material['id']}: {entity} has zero input energy; efficiency is undefined")
            exact = 100 * returned["watt_hours"] / supplied["watt_hours"]
            ref = slots[len(derivations)]
            expression = (f"({returned['value']} {returned['unit']} / "
                          f"{supplied['value']} {supplied['unit']}) * 100")
            derivations.append({"id": ref, "expression": expression, "result": f"{exact}%",
                                "operands": [material["id"]]})
            examples.append({"entity": entity, "calculation": ref, "givens": material["id"],
                             "status": material["status"], "method": rule["id"],
                             "input": {k: supplied[k] for k in ("value", "unit", "span")},
                             "return": {k: returned[k] for k in ("value", "unit", "span")},
                             "exact_percent": str(exact)})
            if len(derivations) == len(slots):
                return derivations, examples
    return derivations, examples
