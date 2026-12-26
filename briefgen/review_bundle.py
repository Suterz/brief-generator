"""Experimental bridge between review packets and the source-backed web bundle.

Keep the public workflow unchanged until a reviewer and its consumers have
qualified. A bundle with local citations uses an explicit new version and
requires a reader that understands claim-level evidence.
"""
from copy import deepcopy
import json

from .contracts import ASSIGNMENT, canonical, check_brief, digest, index, read, validate, verify_snapshots, web_sources
from .educational_quality import check_bundle
from .repair_budget import repair_settings, verify_budget
from .review_revision import Revision, inventory, origins_for
from .reviewer_integrated import PACKET, decide, messages, schema_for


FIELDS = {"schema_version", "workflow", "request", "assignment", "evidence", "brief"}


def bind(bundle, retrieval, *, packet_evidence=False):
    """Authenticate the original evidence and rebuild every dependency from the persisted artifact."""
    # The reviewer presents the excerpts in document order with each quote last.
    # Normalize the caller's objects just as saving and loading the bundle does.
    bundle = json.loads(canonical(bundle))
    check_bundle(bundle)
    if bundle.get("workflow") != "semantic-web-v1":
        raise ValueError("expected a web brief")
    request, assignment, pack, brief = (bundle[k] for k in ("request", "assignment", "evidence", "brief"))
    validate(ASSIGNMENT, assignment)
    if digest(assignment) != pack["assignment_sha256"]:
        raise ValueError("assignment changed")
    check_brief(request, pack, brief, mechanical_only=True)
    if packet_evidence:
        # Keep the research record readable by the story consumer. A
        # question can remain unlinked without becoming a teaching gap.
        if assignment["clarification"]:
            raise ValueError("caller clarification required before review")
        questions = index(assignment["requirements"])
        for row in [*brief["content"]["facts"], *pack["passages"]]:
            if set(row["requirements"]) - questions.keys():
                raise ValueError(f"{row['id']}: unknown research question")
    verify_snapshots(pack, retrieval)
    local = {}
    if bundle["schema_version"] == "BriefBundle/2" and set(bundle) == FIELDS | {"claim_citations"}:
        citations = bundle["claim_citations"]
        if (not isinstance(citations, dict) or set(citations) != {"brief_sha256", "records"}
                or citations["brief_sha256"] != digest(brief)
                or not isinstance(citations["records"], dict) or not citations["records"]):
            raise ValueError("claim citations belong to a different brief")
        local = citations["records"]
    elif bundle["schema_version"] != "BriefBundle/1" or set(bundle) != FIELDS:
        raise ValueError("unsupported bundle version or fields")
    packet = {"original_request": request, "assignment": assignment, "complete_brief": brief["content"],
              "retained_excerpts": [{k: row[k] for k in ("id", "source_id", "start", "end", "quote")}
                                    for row in pack["passages"]],
              "material_roles": {m["id"]: m["status"] for m in request["material"]},
              "evidence_rule": "For each claim, excerpts outside its citation map are collected but uncited."}
    if local:
        packet["local_evidence"] = local
    if packet_evidence and (sources := web_sources(pack["sources"], pack["passages"])):
        packet["web_sources"] = sources
    _, mapping, _, checked = inventory(brief["content"], origins_for(packet), local)
    packet.update(citation_map=mapping, checked_calculations=checked)
    return Revision(packet)


def readable_bundle(out, bundle, retrieval, *, packet_evidence=False):
    """A draft pointer is not a verified attribution under whole-packet review."""
    from .workflow import readable_brief

    revision = bind(bundle, retrieval, packet_evidence=packet_evidence)
    readable_brief(out, bundle["request"], bundle["evidence"], revision.content,
                   local_claims=None if packet_evidence else revision.local_claims(), packet_evidence=packet_evidence)


def evaluate(bundle, retrieval, bundle_sha256, final, *, execution, comparisons=False, packet_evidence=False):
    """Apply only the original submitted actions to an isolated copy of the exact reviewed object."""
    if digest(bundle) != bundle_sha256:
        raise ValueError("stale bundle, including revision or source metadata")
    revision = bind(bundle, retrieval, packet_evidence=packet_evidence)
    outcome = decide(revision, final, execution=execution, comparisons=comparisons, packet_evidence=packet_evidence)
    outcome["bundle_sha256"] = bundle_sha256
    if "candidate" not in outcome:
        return outcome, None
    change = outcome["candidate"]
    copy = deepcopy(bundle)
    copy["brief"]["revision"] += 1
    copy["brief"]["content"] = deepcopy(change["packet"]["complete_brief"])
    local = change["packet"].get("local_evidence", {})
    if local:
        copy["schema_version"] = "BriefBundle/2"
        copy["claim_citations"] = {"brief_sha256": digest(copy["brief"]), "records": deepcopy(local)}
    else:
        copy["schema_version"] = "BriefBundle/1"
        copy.pop("claim_citations", None)
    try:
        if bind(copy, retrieval, packet_evidence=packet_evidence).revision != change["revision"]:
            raise ValueError("persisted evidence map differs from reviewed candidate")
    except ValueError as error:
        outcome["errors"].append(str(error))
        outcome["decision"] = "incomplete"
        return outcome, None
    outcome["candidate_sha256"] = digest(copy)
    return outcome, copy


def read_packet_trial(document, directory):
    """Open a research handoff only with the matching final review and original repair allowance.

    The nested draft remains in its native format. A local citation or a
    version change on a draft alone cannot grant packet-wide access.
    """
    if (document.get("schema_version") != PACKET
            or set(document) != {"schema_version", "reviewed_bundle", "outcome_sha256"}):
        raise ValueError("expected a complete packet trial")
    bundle = document["reviewed_bundle"]
    report = read(directory / "outcome.json")
    if (digest(report) != document["outcome_sha256"] or report.get("evidence_policy") != PACKET
            or report.get("release") is not False or report.get("qualification_credit") != 0
            or report.get("status") != "accept" or report.get("accepted_sha256") != digest(bundle)
            or not report.get("history")):
        raise ValueError("missing or stale packet trial clearance")
    settings = repair_settings(directory)
    if not (directory / "repair-budget.json").is_file():
        raise ValueError("missing packet trial repair budget")
    history = report["history"]
    if (not isinstance(history, list) or not all(isinstance(row, dict) for row in history)
            or len(history) > settings["limit"] + 1 or "ticket" in history[-1]):
        raise ValueError("invalid packet trial review history")
    root = directory / f"review-{len(history):02}"
    revision = bind(bundle, directory / "retrieval", packet_evidence=True)
    initial_revision = bundle["brief"]["revision"] - len(history) + 1
    charges = [(row.get("ticket"), str(directory.resolve()), "integrated_revision", initial_revision + n)
               for n, row in enumerate(history[:-1], 1)]
    verify_budget(settings, report, charges=charges)
    options = {"comparisons": report["comparisons"], "packet_evidence": True}
    inputs = messages(revision, lesson_first=report["lesson_first"], **options)
    token = digest({"bundle": bundle, "messages": inputs, "schema": schema_for(revision, **options)})
    result = read(root / "return.json")
    last = history[-1]
    reservation = {"token": token, "revision": revision.revision, "bundle_sha256": digest(bundle),
                   "prior_sha256": digest([settings, report["repair_history"], history[:-1]])}
    if (read(root / "reservation.json") != reservation or read(root / "bundle.json") != bundle
            or result.get("execution") is not True
            or last.get("decision") != "accept" or last.get("bundle_sha256") != digest(bundle)
            or last.get("return_sha256") != digest(result) or last.get("response_id") != result.get("id")
            or last.get("token") != token or result.get("token") != token):
        raise ValueError("final review differs from the packet trial")
    decision = decide(revision, result["final"], execution=True, **options)
    decision["bundle_sha256"] = digest(bundle)
    if (decision["decision"] != "accept" or digest(decision) != last.get("review")
            or decision != read(root / "decision.json")):
        raise ValueError("packet trial has no matching clearance for the final revision")
    return bundle, settings
