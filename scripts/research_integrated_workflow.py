"""Exercise review → deterministic correction → fresh review in a separate research directory."""
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.repair_budget import bind_budget, claim, repair_settings, ticket_history, verify_budget
from briefgen.review_bundle import bind, evaluate, readable_bundle
from briefgen.reviewer_integrated import PACKET, messages, schema_for
from scripts.research_q8_audit import read_session
from scripts.research_q8_capture import body
from scripts.research_q8_diagnostic_ledger import settlement
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_integrated import MODEL, WEIGHTS


def q8_reviewer(tokenizer, transact, *, seed, prior_ids):
    """Adapt a supervised capture to the trial. Only the supervisor may start a session.

    transact reserves the supplied binding before dispatch, captures one request
    and returns its session directory. Its own verdict is never used here.
    """
    ids = set(prior_ids)

    def invoke(label, inputs, schema, token):
        request = body(inputs, schema=schema, seed=seed)
        render = {**offline_render(tokenizer, request), "request_sha256": digest(request)}
        binding = {"label": label, "token": token, "request_sha256": render["request_sha256"]}
        folder = transact(dict(binding), request, dict(render))
        entry = read(folder / f"{label}.attempt.json")
        if digest(request) != binding["request_sha256"] or any(entry.get(k) != v for k, v in binding.items()):
            raise ValueError("capture differs from the requested brief review")
        model = read_session(folder, MODEL)
        if digest(model) != WEIGHTS:
            raise ValueError("unexpected Q8 reviewer model or configuration")
        receipt = settlement(folder, entry, request, model, tokenizer, render, ids)
        audit = receipt["audit"]
        raw = read(folder / f"{label}.response.json")
        final = raw["choices"][0]["message"].get("content") or ""
        if raw["id"] != audit["raw_id"] or digest(final) != audit["final_sha256"]:
            raise ValueError("submitted answer changed after verification")
        ids.add(audit["raw_id"])
        return {"token": token, "id": audit["raw_id"], "final": final, "receipt": receipt,
                "execution": audit["execution"] and audit["contract"] == "pass"}

    return invoke


def trial(bundle, retrieval, out, invoke, *, ledger=None, comparisons=False, lesson_first=False,
          packet_evidence=False):
    """The caller owns execution authentication; this trial has no power to publish a brief."""
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    settings = bind_budget(out, source=retrieval.parent, ledger=ledger)
    limit, ledger = settings["limit"], Path(settings["ledger"])
    spending = {"repair_budget": settings, "repair_history": ticket_history(settings)}
    seen, responses, history = set(), set(), []
    options = {"comparisons": comparisons, "packet_evidence": packet_evidence}
    status = "incomplete"
    for attempt in range(1, limit + 2):
        revision = bind(bundle, retrieval, packet_evidence=packet_evidence)
        if revision.revision in seen:
            status = "repeated_revision"
            break
        seen.add(revision.revision)
        root = out / f"review-{attempt:02}"
        root.mkdir()
        save(root / "bundle.json", bundle)
        inputs = messages(revision, lesson_first=lesson_first, **options)
        schema = schema_for(revision, **options)
        request = {"bundle": bundle, "messages": inputs, "schema": schema}
        token = digest(request)
        reservation = {"token": token, "revision": revision.revision, "bundle_sha256": digest(bundle)}
        if packet_evidence:
            # Bind prior reviews and inherited spending outside the model request.
            reservation["prior_sha256"] = digest([settings, spending["repair_history"], history])
        save(root / "reservation.json", reservation)
        result = invoke(root.name, inputs, schema, token)
        save(root / "return.json", result)
        verify_budget(repair_settings(out), spending)
        if (digest(request) != token or read(root / "reservation.json") != reservation
                or digest(read(root / "bundle.json")) != reservation["bundle_sha256"]):
            raise ValueError("review inputs or reservation changed during execution")
        if (not isinstance(result, dict) or result.get("token") != token
                or not isinstance(result.get("id"), str) or not result["id"].strip() or result["id"] in responses
                or not isinstance(result.get("final"), str) or type(result.get("execution")) is not bool):
            break
        responses.add(result["id"])
        decision, candidate = evaluate(bundle, retrieval, reservation["bundle_sha256"],
                                       result["final"], execution=result["execution"], **options)
        save(root / "decision.json", decision)
        history.append({"bundle_sha256": digest(bundle), "review": digest(decision), "token": token,
                        "return_sha256": digest(result),
                        "decision": decision["decision"], "response_id": result["id"]})
        if candidate is None:
            status = decision["decision"]
            if status == "accept":
                readable_bundle(root, bundle, retrieval, packet_evidence=packet_evidence)
            break
        if decision["candidate"]["revision"] in seen:
            status = "repeated_revision"
            break
        if attempt > limit:
            status = "resource_limit_reached"
            break
        ticket = claim(ledger, str(out.resolve()), "integrated_revision", candidate["brief"]["revision"])
        if ticket is None:
            status = "resource_limit_reached"
            break
        spending["repair_history"] = ticket_history(settings)
        history[-1]["ticket"] = ticket
        save(root / "candidate.json", candidate)
        bundle = read(root / "candidate.json")
        if digest(bundle) != decision["candidate_sha256"]:
            raise ValueError("revision changed after application")
    verify_budget(repair_settings(out), spending)
    # Another stage may append tickets after our final packet reservation.
    tickets = spending["repair_history"] if packet_evidence else ticket_history(settings)
    report = {"status": status, "history": history, "repair_budget": settings,
              "repair_history": tickets, "qualification_credit": 0, "release": False,
              "accepted_sha256": digest(bundle) if status == "accept" else None}
    if packet_evidence:
        report.update(evidence_policy=PACKET, comparisons=comparisons, lesson_first=lesson_first)
    save(out / "outcome.json", report)
    if packet_evidence and status == "accept":
        # Deliberately distinct from a public web approval or a v1/v2 bundle.
        if retrieval.is_dir():
            (out / "retrieval").symlink_to(retrieval.resolve(strict=True), target_is_directory=True)
        else:
            (out / "retrieval").mkdir()
        (out / "explanation.md").symlink_to(root.name + "/explanation.md")
        save(out / "bundle.json", {"schema_version": PACKET, "reviewed_bundle": bundle,
                                   "outcome_sha256": digest(report)})
    return report
