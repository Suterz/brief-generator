"""Build a targeted challenge of actual scientific objections, without grading data."""
import json

from briefgen.contracts import digest, read
from briefgen.reviewer_integrated import DETECT_POLICY


DETECT = "q8-1214-integrated-science-packet-detect-3dc72c2"
PACKET = "q8-1214-integrated-science-packet-648ca58"
SOURCES = {
    ("historical", 10): (DETECT, "review-001", "5a9af43a14ceebe2523fd200c04fde9d887ed3945704cf0dd9b6fe4b53d5a4a7"),
    ("matched", 7): (DETECT, "review-004", "80cce75799f3e32b1126394d0b3fcb23660978321866d9d1c4b5960d32a60334"),
    ("historical", 16): (DETECT, "review-005", "bd04308bee546c69aeafc0cc972fc5843ba58a9fccaf2eee45918768eb3a3996"),
    ("matched", 9): (PACKET, "review-008", "e4ef2743fbd34f6b836799655d0eb51f461d9def8c305f06397ab58a57b638d7"),
}
CHALLENGE = """The proposed_objections are hypotheses about the original lesson. Evaluate them independently.
Keep only objections that would require changing this lesson for the stated learner. Read the sentence
in its surrounding explanation: a statement can describe the method or case currently being taught
without asserting a rule for every case. Test the proposed rationale against the retained evidence:
the evidence must bear on the same event or relationship at the stated scope. A possible variation
or an optional additional explanation is not itself a material defect. If a location has a valid
objection and an extraneous rationale, give just the valid objection and decisive reason.

In basis, briefly distinguish the objection that matters, if any, from the rejected ones. In findings,
report only the supplied locations with confirmed objections; do not propose new locations or edits.
An empty list records that none of these objections requires a change. Use unresolved only when
the evidence cannot settle a question the learner actually needs answered."""
POLICY = DETECT_POLICY.rsplit("\n\n", 1)[0] + "\n\n" + CHALLENGE


def inputs(archive, messages, ref, revision):
    worker, label, pin = SOURCES[ref["block"], ref["position"]]
    panel = archive / worker / "panel"
    inventory = read(panel / "experiment.json")["inventory"]
    if inventory["sources"][label] != {**ref, "revision": revision.revision}:
        raise ValueError("objections refer to a different reviewed lesson")
    path, = panel.glob(f"session-*/{label}.response.json")
    text = read(path)["choices"][0]["message"]["content"]
    if digest(text) != pin:
        raise ValueError("different submitted objections")
    rows = [{k: row[k] for k in ("location", "reason")} for row in json.loads(text)["findings"]]
    locations = [row["location"] for row in rows]
    if not locations or len(set(locations)) != len(locations) or set(locations) - revision.targets.keys():
        raise ValueError("invalid objection addresses")
    user = json.loads(messages[1]["content"])
    user["proposed_objections"] = rows
    return [{"role": "system", "content": POLICY},
            {"role": "user", "content": json.dumps(user, ensure_ascii=False, separators=(",", ":"), allow_nan=False)}], locations
