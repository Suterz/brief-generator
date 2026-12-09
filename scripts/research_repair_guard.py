"""Offline proof of stable repair targets and citation-only postconditions."""
from copy import deepcopy

from briefgen.contracts import digest
from briefgen.evidence_refs import resolve_quote
from briefgen.semantic import field


ID_COLLECTIONS = {"facts", "steps", "visible_relationships"}


def bind_target(brief, target):
    if target["brief_sha256"] != digest(brief):
        raise ValueError("target belongs to a different brief revision")
    content = brief["content"]
    owner, attribute = target["owner"], target["field"]
    if owner in ID_COLLECTIONS:
        matches = [i for i, row in enumerate(content[owner]) if row["id"] == target["id"]]
        if len(matches) != 1:
            raise ValueError("stable repair ID is missing or ambiguous")
        path = f"/{owner}/{matches[0]}/{attribute}"
    elif owner in {"introduction", "conclusion", "example", "transfer"} and not target.get("id"):
        path = f"/{owner}/{attribute}"
    else:
        raise ValueError("unsupported repair owner")
    if not attribute or "/" in attribute or attribute == "id":
        raise ValueError("repair targets must name one mutable field")
    parent, key, _ = field(content, path)
    if digest(parent[key]) != target["before_sha256"]:
        raise ValueError("original field does not match the finding")
    return path


def citation_postcondition(before, after, target, source_id, quote):
    """Check exact effect on a scratch candidate; this does not judge semantic support."""
    if before["evidence"] != after["evidence"] or before["request"] != after["request"]:
        raise ValueError("citation repair changed frozen evidence or request")
    path = bind_target(before["brief"], target)
    if not path.endswith("/evidence_ids"):
        raise ValueError("citation-only repair must address an evidence_ids binding")
    excerpts = [row["quote"] for row in before["evidence"]["passages"] if row["id"] == source_id]
    if len(excerpts) != 1 or not resolve_quote(excerpts[0], quote):
        raise ValueError("binding must identify a unique exact witness in the retained passage")
    expected = deepcopy(before["brief"]["content"])
    actual = after["brief"]["content"]
    a, field_name, _ = field(expected, path)
    b, _, _ = field(actual, path)
    if source_id in a[field_name] or b[field_name] != [*a[field_name], source_id]:
        raise ValueError("required citation was not appended to the targeted field")
    a[field_name] = b[field_name]
    if expected != actual:
        raise ValueError("citation-only repair changed another field")
    return path
