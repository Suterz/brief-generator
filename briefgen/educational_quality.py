"""EducationalQuality/1 on the active subset of the preserved benchmark v2."""
from pathlib import Path

from .contracts import digest, read


ACTIVE_MANIFEST = Path(__file__).resolve().parents[1] / "benchmarks/reviewer-v8-cases-v3.json"
ACTIVE_SHA = "8757ca2bbd5454a471e9c71ffa643c0f5d2fe07086bc8937a81b26cb573bb45b"
RETIRED_TOPIC = "01"
RETIRED_BUNDLES = frozenset({
    "8167994460fdcdcd2bcd974047d527abaac19e10c8a36adf522c27ca59a62e7c",
    "720b16716da4c8e9808a6016a2d6acdcc3fa6d7dc597cb1f2964c287bc1b2d1d",
})
RETIRED_MESSAGES = frozenset({
    "d894a9d6d1633e4e450178431e5f8e8b648e910ec6e738610003737ed91d41df",
    "afc5df86fdbabcaf225e514c3037ce71ee1accde5ce335c0fcbc1116d1351d37",
})
RETIRED_QUESTION = "eb9ed50061dbf248f0e3ce76731b37b97628f28b838c3befee18d3f964adef70"


def active_ref(row):
    """Topic IDs here refer only to the historical reviewer benchmark."""
    return row.get("topic") != RETIRED_TOPIC and row.get("bundle_sha256") not in RETIRED_BUNDLES


def check_manifest(cases):
    for kind in ("accepted", "flawed"):
        if RETIRED_TOPIC in cases[kind] or any(
                Path(path).as_posix().endswith(("web-cohort-recovered-6f114b5/01", "web-cohort-all-deepseek-997844d/01"))
                for path in cases[kind].values()):
            raise ValueError("retired historical benchmark: use reviewer-v8-cases-v3.json")


def check_bundle(bundle):
    if digest(bundle) in RETIRED_BUNDLES or digest(bundle.get("request", {}).get("question")) == RETIRED_QUESTION:
        raise ValueError("retired historical benchmark: bundle cannot be reviewed")


def evaluation_policy(profile, cases):
    check_manifest(cases)
    if profile != "educational":
        return None
    policy = read(ACTIVE_MANIFEST.parent / "educational-quality-v1.json")
    if digest(cases) != ACTIVE_SHA or digest(policy) != "5828f1ae39c9e10fe2720eee3cada24bbfdfb543fb2bba1aef7bda5e147ac4af":
        raise ValueError("expected the frozen active v3 cohort and EducationalQuality/1")
    policy["benchmark"] = ACTIVE_MANIFEST.name
    del policy["flawed"][RETIRED_TOPIC]
    return policy


def expected_decision(policy, kind, topic):
    if topic == RETIRED_TOPIC:
        raise ValueError("retired historical benchmark cannot be scored")
    if kind == "accepted":
        return "accept"
    return policy["flawed"][topic]["decision"] if policy else "reject"
