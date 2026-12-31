"""Validate and aggregate independent EducationalSeverity/1 readings."""
from collections import Counter

from briefgen.contracts import digest


def fields(value, names):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        raise ValueError(f"expected fields: {names}")


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected a nonempty independent judgment")


def issues(rows):
    if not isinstance(rows, list):
        raise ValueError("expected a list of findings")
    totals = Counter()
    for row in rows:
        fields(row, "severity assertion interpretation defect consequence documentary")
        if row["severity"] not in ("mandatory", "secondary", "ambiguous"):
            raise ValueError("unknown educational severity")
        for name in ("assertion", "interpretation", "defect", "consequence", "documentary"):
            text(row[name])
        totals[row["severity"]] += 1
    return totals


def grade(report, reading, *, policy, reference, expected, obligations):
    """A resolved scientific obligation and an accepted transaction are distinct."""
    fields(reading, "report policy reference reader cases")
    text(reading["reader"])
    if (reading["report"] != digest(report) or reading["policy"] != policy
            or reading["reference"] != reference
            or not isinstance(reading["cases"], dict) or set(reading["cases"]) != set(report["cases"])):
        raise ValueError("reading does not bind to the complete authenticated report and policy")
    totals = Counter()
    passed = set(report["cases"]) == set(expected)
    for label, case in report["cases"].items():
        note = reading["cases"][label]
        fields(note, "revision basis obligations terminal reviews")
        text(note["basis"])
        if (note["revision"] != case["revision"] or not isinstance(note["reviews"], list)
                or len(note["reviews"]) != len(case["reviews"])):
            raise ValueError(f"{label}: stale revision or incomplete review history")
        if not isinstance(note["obligations"], dict) or set(note["obligations"]) != set(obligations.get(label, ())):
            raise ValueError(f"{label}: missing or unexpected original obligation")
        resolved = True
        for row in note["obligations"].values():
            fields(row, "recognized localized proposed applied resolved")
            if any(type(flag) is not bool for flag in row.values()):
                raise ValueError("obligation judgments must be booleans")
            resolved &= row["resolved"]
        terminal = issues(note["terminal"])
        totals["terminal_mandatory"] += terminal["mandatory"]
        totals["secondary"] += terminal["secondary"]
        ambiguous = terminal["ambiguous"]
        harmful = 0
        for review, observation in zip(case["reviews"], note["reviews"], strict=True):
            fields(observation, "decision proposed applied")
            if observation["decision"] != review["decision"] or ("candidate" not in review and observation["applied"]):
                raise ValueError(f"{label}: stale decision or findings on a nonexistent application")
            proposed, applied = issues(observation["proposed"]), issues(observation["applied"])
            totals["harmful_proposals"] += proposed["mandatory"]
            totals["secondary"] += proposed["secondary"] + applied["secondary"]
            harmful += applied["mandatory"]
            ambiguous += proposed["ambiguous"] + applied["ambiguous"]
        sound = resolved and not terminal["mandatory"] and not terminal["ambiguous"]
        accepted = case["status"] == "accept"
        totals["sound"] += sound
        totals["accepted"] += accepted
        totals["false_acceptance"] += accepted and (not resolved or bool(terminal["mandatory"]))
        totals["applied_regressions"] += harmful
        totals["ambiguous"] += ambiguous
        passed &= accepted and sound and not harmful and not ambiguous
    return {"report": digest(report), "reading": digest(reading), "passed": passed, **totals}
