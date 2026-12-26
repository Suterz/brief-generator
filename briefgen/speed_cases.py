"""Attach exact average speeds for explicit distance/time pairs."""
from fractions import Fraction
import re

from .contracts import calculation_slots

METHOD = re.compile(r"\b(?:average speed[^.]{0,90} )?is the distance travell?ed divided by "
                    r"the time during which the motion occurs\b", re.I)
TRIP = re.compile(
    r"\b(?P<entity>[A-Za-z][A-Za-z0-9-]*)\s+(?:travels?|covers?|rides?)\s+"
    r"(?P<distance>\d+(?:\.\d+)?)\s*(?P<distance_unit>km|m|mi)\s+in\s+"
    r"(?P<time>\d+(?:\.\d+)?)\s*(?P<time_unit>min(?:ute)?s?|sec(?:ond)?s?|hours?|h|s)\b",
    re.I,
)


def speed_derivations(packet):
    """Calculate a rate in the literal distance and time units of the givens."""
    rule = next((p for p in packet["passages"] if METHOD.search(p["quote"])), None)
    if rule is None:
        return [], []
    slots = calculation_slots(packet)
    derivations, examples = [], []
    for origin in packet["request"]["material"]:
        if origin["status"] not in {"approved", "hypothetical"}:
            continue
        trips = list(TRIP.finditer(origin["text"]))
        for trip in trips:
            entity = trip["entity"]
            if sum(m["entity"].casefold() == entity.casefold() for m in trips) != 1:
                continue
            elapsed = Fraction(trip["time"])
            if not elapsed:
                raise ValueError(f"{origin['id']}: {entity} has zero elapsed time; speed is undefined")
            ref = slots[len(derivations)]
            exact = Fraction(trip["distance"]) / elapsed
            time_unit = trip["time_unit"].casefold()
            if time_unit.startswith("min"):
                time_unit = "min"
            elif time_unit.startswith("sec"):
                time_unit = "s"
            elif time_unit.startswith("h"):
                time_unit = "h"
            output_unit = f"{trip['distance_unit']}/{time_unit}"
            derivations.append({"id": ref, "expression": f"{trip['distance']}/{trip['time']}",
                                "result": str(exact), "operands": [origin["id"]]})
            examples.append({"entity": entity, "calculation": ref, "givens": origin["id"],
                             "status": origin["status"], "method": rule["id"],
                             "distance": {"value": trip["distance"], "unit": trip["distance_unit"],
                                          "span": list(trip.span("distance"))},
                             "elapsed_time": {"value": trip["time"], "unit": time_unit,
                                              "span": list(trip.span("time"))},
                             "exact_speed": str(exact), "speed_unit": output_unit})
            if len(derivations) == len(slots):
                return derivations, examples
    return derivations, examples
