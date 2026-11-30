"""Deterministic checks for explicitly worded input/return energy examples.

This is a narrow contradiction check. It does not infer entities, semantic
equivalence, or experimental conditions from unresolved prose.
"""
from fractions import Fraction
import re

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
                    "value": str(value), "unit": unit,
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
