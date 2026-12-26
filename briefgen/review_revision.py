"""Claim addresses and evidence closure for a single immutable review input.

The public brief still owns facts and dependencies. Local citations cover
individual assertions whose supporting passage would otherwise have to be
attached to an unrelated fact. They travel with the revision, never in a
process-global citation cache.
"""
from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass

from .contracts import (HASH, ID, REQUEST, WEB_BODY, check_equation, digest, index, index_evidence, obj,
                        stated_percentages, validate, verify_teaching_order)
from .reviewer_v8 import _split_sentences


LOCAL_EVIDENCE = {
    "type": "object",
    "additionalProperties": obj(target_sha256=HASH, sources={"type": "array", "items": ID, "minItems": 1}),
}


@dataclass(frozen=True)
class Target:
    path: tuple
    value: object
    start: int = 0
    end: int | None = None

    def identity(self, location):
        return digest([location, self.path, self.start, self.end, self.value])


def calculations(content, origins):
    entries = index(content["derivations"])
    if entries.keys() & origins.keys():
        raise ValueError("calculation and source IDs collide")
    checked = {}
    for key, row in entries.items():
        if not set(row["operands"]) <= origins.keys():
            raise ValueError(f"{key}: unavailable operand")
        check_equation(row["expression"], row["result"], allow_powers=True)
        checked[key] = f'{row["expression"]}; recomputed result: {row["result"]}'
    return checked


def get(root, path):
    for part in path:
        root = root[part]
    return root


def origins_for(packet):
    request = validate(REQUEST, packet["original_request"])
    material, excerpts, _ = index_evidence(request["material"], packet["retained_excerpts"],
                                           packet["complete_brief"]["derivations"])
    if packet["material_roles"] != {k: v["status"] for k, v in material.items()}:
        raise ValueError("caller material status changed")
    for entry in excerpts.values():
        if not entry["quote"].strip() or entry["start"] < 0 or entry["end"] - entry["start"] != len(entry["quote"]):
            raise ValueError("invalid retained passage")
    return {**{k: v["quote"] for k, v in excerpts.items()},
            **{k: v["text"] for k, v in material.items() if v["status"] in {"approved", "hypothetical"}}}


def inventory(content, origins, local):
    """Use declared IDs, including earlier facts in requires. Match legacy sentence boundaries."""
    validate(WEB_BODY, content)
    try:
        validate(LOCAL_EVIDENCE, local)
    except ValueError as error:
        raise ValueError(f"stale or invalid local evidence: {error}") from error
    facts = index(content["facts"])
    outline = [content["introduction"], *content["steps"], content["conclusion"]]
    steps = verify_teaching_order(outline, facts)
    checked = calculations(content, origins)
    operands = {d["id"]: set(d["operands"]) for d in content["derivations"]}
    fact_refs = {key: set(row["evidence_ids"]) for key, row in facts.items()}
    targets, mapping, extra = {}, {}, set()

    def refs(ids):
        if set(ids) - facts.keys():
            raise ValueError("undefined fact")
        return set().union(*(fact_refs[k] for k in ids))

    def add(loc, target, direct, inherited=(), *, expanded=False):
        if loc in targets:
            raise ValueError(f"{loc}: duplicate address")
        targets[loc] = target
        if expanded:
            extra.add(loc)
        direct = set(direct)
        if loc in local:
            if loc.startswith(("facts/", "derivations/")):
                raise ValueError("use a native fact binding or calculation operands")
            row = local[loc]
            sources = row["sources"]
            if (row["target_sha256"] != target.identity(loc) or not sources or sources != sorted(set(sources))
                    or set(sources) - origins.keys() or set(sources) & (direct | set(inherited))):
                raise ValueError(f"{loc}: stale or invalid local evidence")
            direct.update(sources)
        via = set(inherited) - direct
        allowed = direct | via
        if allowed - origins.keys() - checked.keys():
            raise ValueError(f"{loc}: unavailable source")
        arithmetic = allowed & checked.keys()
        if not loc.startswith("derivations/"):
            arithmetic.update(k for k, required in operands.items() if required and required <= allowed)
        mapping[loc] = {"direct": sorted(direct - checked.keys()),
                        "via_declared_prerequisites": sorted(via), "checked_arithmetic": sorted(arithmetic)}

    def prose(prefix, path, direct, inherited=()):
        field = get(content, path)
        end = 0
        for i, text in enumerate(_split_sentences(field)):
            start = field.index(text, end)
            end = start + len(text)
            add(f"{prefix}[{i}]", Target(path, text, start, end), direct, inherited)

    for i, (key, row) in enumerate(facts.items()):
        if any(not r["valid"] for r in stated_percentages(row["proposition"])):
            raise ValueError(f"{key}: invalid reported ratio")
        add("facts/" + key, Target(("facts", i, "proposition"), row["proposition"]), fact_refs[key])
        add("scopes/" + key, Target(("facts", i, "scope"), row["scope"]), fact_refs[key], expanded=True)
    closure = dict(fact_refs)
    for i, row in enumerate(outline):
        path = (("introduction",) if i == 0 else ("conclusion",) if i == len(outline) - 1 else ("steps", i - 1))
        direct = refs(row["fact_ids"])
        inherited = set().union(*(closure[k] for k in row["requires"]))
        closure[row["id"]] = direct | inherited
        prose("/".join(map(str, path)), (*path, "explanation"), direct, inherited)
    for i, row in enumerate(content["terms"]):
        if row["first_step"] not in steps:
            raise ValueError("unknown first-use step")
        add(f"terms/{i}", Target(("terms", i, "definition"), row["definition"]), refs(row["fact_ids"]),
            expanded=True)
    for i, row in enumerate(content["visible_relationships"]):
        prose(f"visible_relationships/{i}", ("visible_relationships", i, "description"), refs(row["fact_ids"]))
    if example := content["example"]:
        if set(example["origin"]) - origins.keys() or set(example["steps"]) - steps.keys():
            raise ValueError("unknown example source or step")
        direct = set(example["origin"]).union(*(refs(steps[k]["fact_ids"]) for k in example["steps"]))
        for name in ("scenario", "assumptions", "result", "limits"):
            prose("example/" + name, ("example", name), direct)
    if transfer := content["transfer"]:
        for name in ("question", "answer", "reasoning"):
            prose("transfer/" + name, ("transfer", name), refs(transfer["fact_ids"]))
    for i, row in enumerate(content["derivations"]):
        add("derivations/" + row["id"], Target(("derivations", i), row), row["operands"], expanded=True)
    if local.keys() - targets.keys():
        raise ValueError("dangling local evidence")
    return targets, mapping, extra, checked


class Revision:
    """A fully addressable copy; authenticate legacy inputs before expanding field coverage."""

    def __init__(self, packet, *, legacy=False):
        self.packet = deepcopy(packet)
        self.origins = origins_for(self.packet)
        self.local = self.packet.get("local_evidence", {})
        self.content = self.packet["complete_brief"]
        self.targets, mapping, self.extra, checked = inventory(self.content, self.origins, self.local)
        if self.packet["checked_calculations"] != checked:
            raise ValueError("stale checked calculations")
        expected = {k: v for k, v in mapping.items() if not legacy or k not in self.extra}
        if self.packet["citation_map"] != expected or (legacy and self.local):
            raise ValueError("citation map disagrees with the declared dependencies")
        self.packet["citation_map"] = mapping
        self.revision = digest(self.packet)

    def authorized(self, location):
        return set().union(*self.packet["citation_map"][location].values())

    def local_claims(self):
        """Export the exact cited assertions, keeping their additional sources separate from fact evidence."""
        if digest(self.packet) != self.revision:
            raise ValueError("stale brief revision")
        result = {}
        for loc, record in self.local.items():
            target = self.targets[loc]
            if record["target_sha256"] != target.identity(loc):
                raise ValueError(f"{loc}: stale claim citation")
            result[loc] = {"text": target.value, "target_sha256": record["target_sha256"],
                           "added_sources": list(record["sources"]),
                           **deepcopy(self.packet["citation_map"][loc])}
        return result

    def apply(self, revision, items, *, packet_evidence=False):
        """Regenerate addresses and keep each local citation with its original assertion."""
        if revision != self.revision or revision != digest(self.packet):
            raise ValueError("stale brief revision")
        edits = {item["location"]: item for item in items}
        if not edits or len(edits) != len(items) or edits.keys() - self.targets.keys():
            raise ValueError("missing or conflicting targets")
        packet = deepcopy(self.packet)
        content = packet["complete_brief"]
        changes, attachments = defaultdict(list), {}
        for loc, target in self.targets.items():
            edit = edits.get(loc, {})
            sources = [e["source"] for e in edit.get("add_evidence", [])]
            if packet_evidence and sources:
                raise ValueError("packet review cannot attach citations")
            # A packet edit replaces the assertion, even when it remains a
            # single sentence. Keep its old hint only on the parent draft.
            carry = loc in self.local and not (packet_evidence and "replacement" in edit)
            if loc.startswith("facts/"):
                get(content, target.path[:-1])["evidence_ids"].extend(sources)
            elif sources or carry:
                attachments[loc] = set(sources).union(self.local.get(loc, {}).get("sources", []))
            if "calculation" in edit:
                old = get(content, target.path)
                old.update(edit["calculation"])
            elif "replacement" in edit:
                changes[target.path].append((target, edit["replacement"]))
        for path, replacements in changes.items():
            text = get(content, path)
            for target, new in sorted(replacements, key=lambda p: p[0].start, reverse=True):
                text = text[:target.start] + new + (text[target.end:] if target.end is not None else "")
            get(content, path[:-1])[path[-1]] = text

        targets, native, _, checked = inventory(content, self.origins, {})
        # A replacement may add sentences. Never slide an existing local citation to its neighbor.
        by_field = defaultdict(list)
        for name, target in targets.items():
            by_field[target.path].append(name)
        offsets, lineage, local = defaultdict(int), {}, {}
        for loc, target in self.targets.items():
            path = target.path
            value = edits.get(loc, {}).get("replacement", target.value)
            pieces = _split_sentences(value) if target.end is not None else [value]
            start = offsets[path]
            names = by_field[path][start:start + len(pieces)]
            if not pieces or len(names) != len(pieces) or (isinstance(value, str)
                    and [targets[k].value for k in names] != pieces):
                raise ValueError(f"{loc}: replacement changes a neighboring assertion")
            offsets[path] += len(pieces)
            lineage[loc] = names
            for name in names:
                missing = attachments.get(loc, set()) - set().union(*native[name].values())
                if missing:
                    if len(names) > 1:
                        raise ValueError(f"{loc}: ambiguous local citation after splitting the assertion")
                    local[name] = {"sources": sorted(missing), "target_sha256": targets[name].identity(name)}
        if any(offsets[path] != len(names) for path, names in by_field.items()):
            raise ValueError("unaccounted claim after editing")
        packet["checked_calculations"] = checked
        if local:
            packet["local_evidence"] = local
        else:
            packet.pop("local_evidence", None)
        packet["citation_map"] = inventory(content, self.origins, local)[1]
        revised = Revision(packet)
        delta = {}
        for loc, names in lineage.items():
            required = {e["source"] for e in edits.get(loc, {}).get("add_evidence", [])}
            for name in names:
                before, after = self.authorized(loc), revised.authorized(name)
                if required - after:
                    raise ValueError(f"{loc}: lost requested evidence")
                if before != after:
                    delta[name] = {"added": sorted(after - before), "removed": sorted(before - after)}
        if self.revision == revised.revision:
            raise ValueError("no revision change")
        return {"parent": revision, "revision": revised.revision, "packet": revised.packet,
                "lineage": lineage, "authorization_changes": delta}
