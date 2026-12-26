"""Web brief writing, review and targeted repair. Models own semantic decisions."""
from copy import deepcopy
import os
from pathlib import Path
import re
import shutil

from .browser import passage_preview, research
from .contracts import (ID, WEB_BODY, CONCISE_CRITIQUE, TEXT, check_brief, choices, digest, obj, passage_neighbors,
                        read, save, seq, verify_snapshots)
from .educational_quality import check_bundle
from .repair_budget import claim, repair_settings
from .runtime import sha
from .workflow import SKILLS, Stop, numbered_content, numbered_content_schema, readable_brief

SYNTH = SKILLS / "synthesize"


def patch_paths(node, prefix=""):
    if isinstance(node, dict):
        children = node.items()
    elif isinstance(node, list):
        children = enumerate(node)
    else:
        return
    for key, value in children:
        path = f"{prefix}/{key}"
        yield path
        yield from patch_paths(value, path)


def repair_plan_schema(content, *, citation_only=False):
    paths = list(patch_paths(content))
    actions = ("research", "revise", "reconsider", "clarify", "unsupported", "no_progress")
    if citation_only:
        paths = [path for path in paths if path.rsplit("/", 1)[-1] in {"evidence_ids", "fact_ids", "origin"}]
        actions = ("revise", "no_progress")
    return obj(action=choices(*actions),
               reason=TEXT, fields=seq(choices(*paths) if paths else TEXT, 0, 8 if paths else 0),
               witnesses=seq(obj(path=TEXT, quote=TEXT), 0, 8))


def prompt_passage(row):
    """Expose the quote and nearby text once while preserving exact offsets."""
    before, after = passage_neighbors(row)
    return {**{key: value for key, value in row.items() if key != "context"},
            "before_quote": before, "after_quote": after}


def packet_for(out, request, assignment, pack, *, research_revision=1):
    notes = []
    open_gaps = []
    for revision in range(1, research_revision + 1):
        path = out / f"support-{revision:02}.json"
        if path.is_file():
            support = read(path)
            notes.extend(support["support_notes"])
            open_gaps = support["open_gaps"]
    return {"request": request, "requirements": assignment["requirements"],
            "passages": [prompt_passage(row) for row in pack["passages"]], "sources": pack["sources"],
            "support_notes": notes, "research_open_gaps": open_gaps,
            "unmapped": sorted({r["id"] for r in assignment["requirements"]} -
                                {key for row in pack["passages"] for key in row["requirements"]})}


def planning_packet(packet, findings, rejection, history):
    references = {key for finding in (rejection["findings"] if rejection else findings)
                  for key in finding.get("evidence_ids", [])}
    summary = {key: packet[key] for key in ("request", "requirements", "research_open_gaps", "unmapped")}
    return {**summary,
            "passages": [{**passage_preview(row), "source_id": row["source_id"],
                          **({"quote": row["quote"]} if row["id"] in references else {})}
                         for row in packet["passages"]],
            "sources": [{"id": row["id"], "url": row["url"]} for row in packet["sources"]],
            "prior_repairs": [{key: value for key, value in item.items() if key != "reason"} for item in history]}


def collapse_identical_facts(content):
    by_id = {}
    repeated = set()
    for fact in content.get("facts", []):
        key = fact["id"]
        if key in by_id:
            if fact != by_id[key]:
                return content
            repeated.add(key)
        else:
            by_id[key] = fact
    if not repeated:
        return content
    result = deepcopy(content)
    result["facts"] = list(by_id.values())
    sections = [result["introduction"], *result["steps"], *result["terms"],
                *result["visible_relationships"], result["conclusion"]]
    if result["transfer"]:
        sections.append(result["transfer"])
    for section in sections:
        ids = section["fact_ids"]
        section["fact_ids"] = [key for i, key in enumerate(ids) if key not in repeated or key not in ids[:i]]
    return result


def make_brief(request, pack, content, revision):
    return {"schema_version": "ContentBrief/1", "request_sha256": digest(request),
            "evidence_sha256": digest(pack), "revision": revision, "content": collapse_identical_facts(content)}


def review(out, call, packet, brief, label):
    candidate = brief["content"]
    ids = [row["id"] for row in candidate["facts"]]
    passage_ids = [row["id"] for row in packet["passages"]]
    span_schema = seq(choices(*passage_ids)) if passage_ids else seq(ID, 0, 0)
    schema = obj(assessments=obj(**{fact_id: obj(spans=span_schema, reasoning=TEXT) for fact_id in ids}),
                 findings=CONCISE_CRITIQUE["properties"]["findings"])
    review_packet = {key: packet[key] for key in ("request", "sources", "passages")}
    review_packet["passages"] = [{key: value for key, value in row.items() if key != "requirements"}
                                 for row in packet["passages"]]
    if "reconsideration" in packet:
        review_packet["reconsideration"] = packet["reconsideration"]
    if "independent_inspection" in packet:
        review_packet["independent_inspection"] = packet["independent_inspection"]
    result = call(f"web-review-{label}", SYNTH / "semantic-review.md",
                  {**review_packet, "candidate": candidate}, schema, 2200)
    save(out / f"web-verdict-{label}.json", {
        "brief_sha256": digest(brief), "decision": "revise" if result["findings"] else "accept", **result,
    })
    return result["findings"]


def field(content, path):
    """Resolve a model-selected JSON pointer, with its exact field schema."""
    if not path.startswith("/") or "~" in path:
        raise ValueError("repair paths must point inside the content")
    keys = path[1:].split("/")
    node, schema = content, WEB_BODY
    parent, key = None, None
    for part in keys:
        if isinstance(node, dict) and "anyOf" in schema:
            schema = schema["anyOf"][0]
        parent = node
        if isinstance(node, list) and part.isascii() and part.isdecimal() and len(part) < 4:
            key = int(part)
            if key >= len(node):
                raise ValueError(f"unknown patch path: {path}")
            schema = schema["items"]
        elif isinstance(node, dict) and part in node and part in schema.get("properties", {}):
            key, schema = part, schema["properties"][part]
        else:
            raise ValueError(f"unknown patch path: {path}")
        node = parent[key]
    return parent, key, schema


def check_patch_paths(pointers):
    if not pointers or len(pointers) != len(set(pointers)) or any(
            second.startswith(first + "/") for first in pointers for second in pointers):
        raise ValueError("repair must name distinct non-overlapping fields")


def normalize_patch_paths(pointers):
    """Use each requested path once; a selected parent already covers its children."""
    unique = list(dict.fromkeys(pointers))
    return [path for path in unique if not any(path.startswith(parent + "/") for parent in unique)]


def patch_content(call, content, packet, plan, feedback, attempt):
    replacement = deepcopy(content)
    pointers = plan["fields"]
    check_patch_paths(pointers)
    updates = {pointer: field(replacement, pointer) for pointer in pointers}
    changes = call(f"web-patch-{attempt:02}", SYNTH / "semantic-patch.md",
                   {**packet, "previous_content": content, "repair_plan": plan, "findings": feedback},
                   obj(**{path: item[2] for path, item in updates.items()}), 1900)
    for pointer, (node, key, _) in updates.items():
        node[key] = changes[pointer]
    return replacement


def bundle_for(request, assignment, pack, brief):
    return {"schema_version": "BriefBundle/1", "workflow": "semantic-web-v1", "request": request,
            "assignment": assignment, "evidence": pack, "brief": brief}


def require_legacy_bundle(bundle, *, draft=False):
    """The v1 planner and intake only understand the original fact bindings."""
    check_bundle(bundle)
    if "reviewed_bundle" in bundle:
        raise Stop("unsupported_brief_version", "This web workflow requires a brief with fact-level citations.")
    if bundle.get("schema_version", "BriefBundle/1") != "BriefBundle/1" or "claim_citations" in bundle:
        raise Stop("unsupported_brief_version", "This web workflow cannot preserve statement citations.")
    if not draft:
        # An older approval can have ambiguous references even when its hashes still match.
        check_brief(bundle["request"], bundle["evidence"], bundle["brief"], mechanical_only=True)


def run(out, call, request, assignment, feedback, *, previous=None, research_revision=1, rejection=None,
        source_checkpoint=None, partial_evidence=None, completed_evidence=None,
        candidate_reviewer=None, frozen_research=False):
    budget = repair_settings(out)
    limit = budget["limit"]
    if previous is not None:
        require_legacy_bundle(previous, draft=True)
    if frozen_research and (previous is None or source_checkpoint is not None):
        raise ValueError("frozen repair requires an existing bundle and no research checkpoint")
    if candidate_reviewer is None:
        profile = os.getenv("BRIEFGEN_REVIEW_PROFILE")
        if profile in (None, ""):
            candidate_reviewer = review
        else:
            from .reviewer_v8 import review_bundle

            def candidate_reviewer(run_out, run_call, packet, candidate, label):
                if "reconsideration" in packet:
                    raise Stop("reviewer_dispute", "Owner disputed the rejection; the receipts are preserved.")
                result = review_bundle(run_out, run_call, request, assignment, pack, candidate,
                                       label, profile=profile)
                if result["decision"] not in {"accept", "reject", "repair"}:
                    raise Stop(result["decision"], "The brief review could not establish a content verdict.")
                return result["findings"]
    ledger = Path(budget["ledger"])
    inspection = {"independent_inspection": feedback} if previous and not rejection and feedback else {}
    if previous:
        pack, brief = previous["evidence"], previous["brief"]
        revision = brief["revision"]
        normalized = collapse_identical_facts(brief["content"])
        if normalized is not brief["content"]:
            revision += 1
            brief = make_brief(request, pack, normalized, revision)
        if source_checkpoint:
            research_revision += 1
            pack = research(out, call, request, assignment, research_revision, feedback,
                            prior=pack, source_checkpoint=source_checkpoint)
            revision += 1
            brief = make_brief(request, pack, brief["content"], revision)
    else:
        revision = 1
        pack = completed_evidence
        if pack is None:
            pack = research(out, call, request, assignment, research_revision, feedback, prior=partial_evidence,
                            source_checkpoint=source_checkpoint)
        packet = packet_for(out, request, assignment, pack, research_revision=research_revision)
        content = call("synthesize-01", SYNTH / "web.md", packet, numbered_content_schema(packet, web=True), 3100)
        brief = make_brief(request, pack, numbered_content(content, mechanical_only=True), 1)

    passed = False
    history = []
    reviewed = {}
    reconsidered = set()
    for attempt in range(1, limit + 3):
        packet = packet_for(out, request, assignment, pack, research_revision=research_revision)
        label = f"{attempt:02}"
        save(out / f"content-brief-{label}.json", brief)
        if not (rejection and attempt == 1):
            try:
                check_brief(request, pack, brief, mechanical_only=True)
            except ValueError as error:
                feedback = [{"kind": "mechanical", "observation": str(error)}]
            else:
                if inspection and attempt == 1:
                    feedback = inspection["independent_inspection"]
                else:
                    review_key = digest({"brief": brief, "packet": packet})
                    if review_key not in reviewed:
                        reviewed[review_key] = candidate_reviewer(out, call, packet, brief, label)
                    feedback = reviewed[review_key]
                    if not feedback:
                        passed = True
                        break
        intake_rejection = (rejection if attempt == 1 else None)
        citation_only = not intake_rejection and bool(feedback) and all(
            item.get("kind") == "citation_gap" and item.get("materiality") == "citation_only"
            for item in feedback)
        plan_packet = {**planning_packet(packet, feedback, intake_rejection, history), **inspection,
                       "rejected_brief": brief, "findings": feedback if not intake_rejection else [],
                       "intake_rejection": intake_rejection}
        if frozen_research or citation_only:
            plan_packet["research_frozen"] = True
        if citation_only:
            plan_packet["citation_only"] = True
        plan = call(f"web-repair-plan-{label}", SYNTH / "semantic-repair.md",
                     plan_packet, repair_plan_schema(brief["content"], citation_only=citation_only), 850)
        action = plan["action"]
        history.append({"brief_sha256": digest(brief), "action": action,
                        "fields": plan["fields"], "reason": plan["reason"]})
        save(out / f"repair-route-{label}.json", {"rejected_brief_sha256": digest(brief), "findings": feedback, **plan})
        if frozen_research and action == "research":
            raise Stop("unresolved_evidence_gap", plan["reason"])
        if action == "clarify":
            raise Stop("caller_input_required", plan["reason"])
        if action == "unsupported":
            raise Stop("unsupported_after_research", plan["reason"])
        if action == "no_progress":
            raise Stop("repeated_failure_without_progress", plan["reason"])
        if action == "reconsider":
            try:
                check_brief(request, pack, brief, mechanical_only=True)
                if not plan["witnesses"] or any(
                        not witness["quote"].strip() or witness["quote"] not in
                        field_text(brief["content"], witness["path"]) for witness in plan["witnesses"]):
                    raise ValueError("reconsideration needs a valid textual field and a literal quote from that field")
                witnesses = sorted({(witness["path"], witness["quote"]) for witness in plan["witnesses"]})
                dispute_key = digest({"brief": brief, "findings": feedback, "witnesses": witnesses})
                if dispute_key in reconsidered:
                    raise ValueError("the same witnesses on the unchanged brief were already declined; "
                                     "choose research, revise the brief, or report the unresolved gap")
            except ValueError as error:
                history[-1]["protocol_error"] = str(error)
                save(out / f"reconsideration-rejected-{label}.json", history[-1])
                continue
            reconsidered.add(dispute_key)
            dispute = {"bundle_sha256": digest(bundle_for(request, assignment, pack, brief)),
                       "findings": feedback, **plan}
            feedback = candidate_reviewer(out, call, {**packet, **inspection, "reconsideration": dispute},
                                          brief, f"{label}-reconsidered")
            if not feedback:
                save(out / "reconsideration.json", dispute)
                passed = True
                break
            continue
        fields = normalize_patch_paths(plan["fields"])
        if fields != plan["fields"]:
            history[-1]["applied_fields"] = fields
            save(out / f"repair-path-normalization-{label}.json", history[-1])
            plan = {**plan, "fields": fields}
        if not claim(ledger, str(out.resolve()), action, attempt):
            raise Stop("resource_limit_reached", "shared content repair limit")
        if action == "research":
            research_revision += 1
            research_feedback = [*feedback, {"model_research_gap": plan["reason"]}]
            if inspection:
                research_feedback.append(inspection)
            pack = research(out, call, request, assignment, research_revision, research_feedback, prior=pack,
                            source_checkpoint=source_checkpoint)
            packet = packet_for(out, request, assignment, pack, research_revision=research_revision)
        if plan["fields"]:
            content = patch_content(call, brief["content"], packet, plan, feedback, attempt)
        else:
            content = brief["content"]
        revision += 1
        next_brief = make_brief(request, pack, content, revision)
        history[-1]["exact_content_and_evidence_repeat"] = (
            next_brief["content"] == brief["content"] and next_brief["evidence_sha256"] == brief["evidence_sha256"])
        brief = next_brief
    if not passed:
        raise Stop("resource_limit_reached", "review attempt limit before acceptance")
    check_brief(request, pack, brief, mechanical_only=True)
    verify_snapshots(pack, out / "retrieval")
    readable_brief(out, request, pack, brief["content"])
    return bundle_for(request, assignment, pack, brief)


def field_text(content, path):
    node, key, _ = field(content, path)
    value = node[key]
    if not isinstance(value, str):
        raise ValueError("reconsideration must specify a textual field")
    return value


def research_history(directory, receipt=None, *, through=None):
    """Bind both the notes used for drafting and the leads a browser can reopen."""
    store = directory / "retrieval"
    revision = latest_research_revision(directory) if through is None else through
    files = {path.name: sha(path) for path in directory.glob("support-*.json")
             if int(path.stem.rsplit("-", 1)[1]) <= revision}
    for path in store.glob("r*-*.json"):
        match = re.fullmatch(r"r(\d+)-\d+\.json", path.name)
        if not match or int(match[1]) > revision:
            continue
        files[path.name] = sha(path)
        record = read(path)
        if record["action"] == "document":
            key = record["result"].get("sha256", "")
            if isinstance(key, str) and re.fullmatch(r"[0-9a-f]{64}", key):
                raw = store / f"{key}.raw"
                files[raw.name] = sha(raw) if raw.is_file() else None
    state = {"research_revision": revision, "research_sha256": digest({"through": revision, "files": files})}
    if receipt is not None and ("repair_budget" in receipt or state.keys() & receipt.keys()) and any(
            receipt.get(k) != v for k, v in state.items()):
        raise ValueError("saved research history changed")
    return state


def copy_research(source, out, checkpoint):
    shutil.copytree(source / "retrieval", out / "retrieval", dirs_exist_ok=True)
    for path in source.glob("support-*.json"):
        shutil.copyfile(path, out / path.name)
    # A resumed repair can already have its own later research rounds.
    research_history(out, checkpoint, through=checkpoint["research_revision"])


def saved_draft(source, request_hash):
    if (source / "bundle.json").is_file():
        require_legacy_bundle(read(source / "bundle.json"))
    draft = read(max(source.glob("content-brief-*.json")))
    if draft["request_sha256"] != request_hash:
        raise ValueError("saved draft does not bind to the original request")
    for path in sorted(source.glob("evidence-*.json"), reverse=True):
        evidence = read(path)
        if digest(evidence) == draft["evidence_sha256"]:
            assignment = read(source / "research-assignment.json")
            if evidence["request_sha256"] != request_hash or digest(assignment) != evidence["assignment_sha256"]:
                raise ValueError("saved evidence does not bind to its request and assignment")
            verify_snapshots(evidence, source / "retrieval")
            terminal = source / "terminal.json"
            return {"brief": draft, "evidence": evidence, "assignment": assignment,
                    **research_history(source, read(terminal) if terminal.is_file() else None)}
    raise ValueError("saved draft has no matching evidence packet")


def saved_research(source, request_hash):
    request = read(source / "topic-request.json")
    outcome = read(source / "job-outcome.json")
    status = outcome["status"]
    assignment = read(source / "research-assignment.json")
    # An external cancellation can precede the first terminal receipt.
    recorded = outcome.get("request_sha256", request_hash if status == "interrupted" else None)
    if digest(request) != request_hash or recorded != request_hash:
        raise ValueError("saved research does not bind to the original request")
    history = research_history(source, outcome)
    if status == "resource_limit_reached" and outcome.get("reason", "").startswith("synthesize-01:"):
        revision = history["research_revision"]
        support = read(source / f"support-{revision:02}.json")
        pack = read(source / f"evidence-{revision:02}.json")
        attempt = read(source / "synthesize-01.input.json")
        response = read(source / "synthesize-01.response.json")
        verify_snapshots(pack, source / "retrieval")
        current = packet_for(source, request, assignment, pack, research_revision=revision)
        attempted, resumed = digest(attempt["packet"]), digest(current)
        # Older jobs looked up revision one when drafting after a research restart.
        # Keep that attempt intact and bind the restored notes and gaps separately.
        omitted = (revision > 1 and "repair_budget" not in outcome and not (source / "repair-budget.json").exists()
                   and not (source / "support-01.json").exists()
                   and attempted == digest({**current, "support_notes": [], "research_open_gaps": []}))
        if (support["disposition"] != "finish_and_write" or response["choices"][0]["finish_reason"] != "length" or
                pack["request_sha256"] != request_hash or pack["assignment_sha256"] != digest(assignment) or
                attempt["call"]["input_sha256"] != attempted or (attempted != resumed and not omitted)):
            raise ValueError("completed research does not bind to the failed drafting attempt")
        return {**history, "assignment": assignment, "completed_evidence": pack,
                "drafting_attempt_sha256": digest(attempt), "synthesis_input_sha256": resumed}
    path = max(source.glob("research-interruption-*.json"))
    interruption = read(path)
    expected = interruption.get("partial_evidence_sha256")
    if not (status == "interrupted" or (status == "resource_limit_reached" and expected)):
        raise ValueError("saved research does not bind to an interrupted run of the original request")
    checkpoint = {**history, "assignment": assignment, "interruption": interruption}
    pointer = source / "source-checkpoint.json"
    if pointer.is_file():
        checkpoint["source_checkpoint"] = read(pointer)
    if expected:
        partial = read(path.with_name(path.name.replace("research-interruption-", "partial-evidence-")))
        if (digest(partial) != expected or partial["request_sha256"] != request_hash or
                partial["assignment_sha256"] != digest(assignment)):
            raise ValueError("saved partial evidence does not bind to the interrupted research")
        verify_snapshots(partial, source / "retrieval")
        checkpoint["partial_evidence"] = partial
    return checkpoint


def latest_research_revision(source):
    revisions = [int(path.stem.rsplit("-", 1)[1])
                 for pattern in ("support-*.json", "research-interruption-*.json") for path in source.glob(pattern)]
    for path in (source / "retrieval").glob("r*-*.json"):
        if match := re.fullmatch(r"r(\d+)-\d+\.json", path.name):
            revisions.append(int(match[1]))
    return max(revisions, default=1)


def check_selected(args, inputs):
    expected = getattr(args, "feedback_sha256", None)
    if expected is not None and digest(inputs) != expected:
        raise ValueError("selected web checkpoint changed")


def resume_research(args, call, request):
    source = args.research_from
    checkpoint = saved_research(source, digest(request))
    check_selected(args, checkpoint)
    copy_research(source, args.out, checkpoint)
    save(args.out / "resumed-research.json", {"source": str(source), **checkpoint})
    save(args.out / "topic-request.json", request)
    save(args.out / "research-assignment.json", checkpoint["assignment"])
    revision = checkpoint["research_revision"]
    if "completed_evidence" in checkpoint:
        pack = checkpoint["completed_evidence"]
        verify_snapshots(pack, args.out / "retrieval")
        current = packet_for(args.out, request, checkpoint["assignment"], pack, research_revision=revision)
        if digest(current) != checkpoint["synthesis_input_sha256"]:
            raise ValueError("copied research differs from the selected synthesis input")
        save(args.out / f"evidence-{revision:02}.json", pack)
        return run(args.out, call, request, checkpoint["assignment"], [], research_revision=revision,
                   completed_evidence=pack)
    feedback = [{"prior_research_interruption": checkpoint["interruption"]}]
    return run(args.out, call, request, checkpoint["assignment"], feedback,
               research_revision=revision + 1,
               partial_evidence=checkpoint.get("partial_evidence"),
               source_checkpoint=checkpoint.get("source_checkpoint"))


def resume_draft(args, call, request):
    source = args.draft_from
    previous = saved_draft(source, digest(request))
    inspection = read(args.feedback) if args.feedback else None
    check_selected(args, {"draft": previous, "inspection": inspection})
    if inspection and inspection["brief_sha256"] != digest(previous["brief"]):
        raise ValueError("independent inspection does not bind to the saved draft")
    copy_research(source, args.out, previous)
    verify_snapshots(previous["evidence"], args.out / "retrieval")
    revision = previous["research_revision"]
    resume = {"source": str(source), **previous}
    save(args.out / "topic-request.json", request)
    save(args.out / "research-assignment.json", previous["assignment"])
    if inspection and (expected := inspection.get("partial_evidence_sha256")):
        pack = next((candidate for path in source.glob("partial-evidence-*.json")
                     if digest(candidate := read(path)) == expected), None)
        if not pack or (pack["request_sha256"] != digest(request) or
                        pack["assignment_sha256"] != digest(previous["assignment"])):
            raise ValueError("saved partial evidence does not bind to the draft repair")
        verify_snapshots(pack, args.out / "retrieval")
        resume["partial_evidence_sha256"] = expected
        saved = previous["brief"]
        previous = {**previous, "evidence": pack,
                    "brief": make_brief(request, pack, saved["content"], saved["revision"] + 1)}
    save(args.out / "resumed-draft.json", resume)
    save(args.out / f"evidence-{revision:02}.json", previous["evidence"])
    return run(args.out, call, request, previous["assignment"], inspection["findings"] if inspection else [],
               previous=previous, research_revision=revision,
               source_checkpoint=inspection.get("source_checkpoint") if inspection else None)


def respond_to_intake(args, call, incoming):
    previous = read(args.prior_run / "bundle.json")
    require_legacy_bundle(previous)
    terminal = read(args.prior_run / "terminal.json")
    rejection = read(args.rejection)
    binding = digest(previous)
    if (terminal["status"] != "accepted" or terminal["bundle_sha256"] != binding
            or terminal["request_sha256"] != digest(incoming) or rejection["bundle_sha256"] != binding
            or rejection["status"] != "brief_repair_required" or not rejection.get("findings")):
        raise ValueError("intake rejection does not bind to the exact accepted brief and request")
    history = research_history(args.prior_run, terminal)
    check_selected(args, {"rejection": rejection, "prior": previous, **history})
    verify_snapshots(previous["evidence"], args.prior_run / "retrieval")
    copy_research(args.prior_run, args.out, history)
    save(args.out / "rejected-bundle.json", previous)
    save(args.out / "rejected-intake.json", rejection)
    return run(args.out, call, previous["request"], previous["assignment"], rejection["findings"],
               previous=previous, research_revision=history["research_revision"], rejection=rejection)
