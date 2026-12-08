"""Versioned evaluation policy layered over the preserved benchmark v2."""
from pathlib import Path

from .contracts import digest, read


def evaluation_policy(profile, cases):
    if profile != "educational":
        return None
    root = Path(__file__).resolve().parent.parent / "benchmarks"
    policy = read(root / "educational-quality-v1.json")
    if digest(cases) != digest(read(root / policy["benchmark"])):
        raise ValueError("EducationalQuality/1 is bound to the frozen v2 cohort")
    return policy


def expected_decision(policy, kind, topic):
    if kind == "accepted":
        return "accept"
    return policy["flawed"][topic]["decision"] if policy else "reject"
