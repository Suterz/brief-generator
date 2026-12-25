"""Exercise review → deterministic correction → fresh review in a separate research directory."""
import os
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.repair_budget import claim, repair_limit
from briefgen.review_bundle import bind, evaluate, readable_bundle
from briefgen.reviewer_integrated import messages, schema_for


def trial(bundle, retrieval, out, invoke, *, ledger=None, comparisons=False):
    """The caller owns execution authentication; this trial has no power to publish a brief."""
    limit = repair_limit()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    ledger = ledger or Path(os.environ.get("BRIEFGEN_REPAIR_LEDGER", out / "repair-ledger.sqlite3"))
    seen, responses, history = set(), set(), []
    status = "incomplete"
    for attempt in range(1, limit + 2):
        revision = bind(bundle, retrieval)
        if revision.revision in seen:
            status = "repeated_revision"
            break
        seen.add(revision.revision)
        root = out / f"review-{attempt:02}"
        root.mkdir()
        save(root / "bundle.json", bundle)
        inputs = messages(revision, comparisons=comparisons)
        schema = schema_for(revision, comparisons=comparisons)
        token = digest({"bundle": bundle, "messages": inputs, "schema": schema})
        save(root / "reservation.json", {"token": token, "revision": revision.revision})
        result = invoke(root.name, inputs, schema, token)
        save(root / "return.json", result)
        if (result.get("token") != token or not result.get("id") or result["id"] in responses
                or not isinstance(result.get("final"), str) or type(result.get("execution")) is not bool):
            break
        responses.add(result["id"])
        decision, candidate = evaluate(bundle, retrieval, digest(read(root / "bundle.json")),
                                       result["final"], execution=result["execution"], comparisons=comparisons)
        save(root / "decision.json", decision)
        history.append({"bundle_sha256": digest(bundle), "review": digest(decision), "token": token,
                        "decision": decision["decision"], "response_id": result["id"]})
        if candidate is None:
            status = decision["decision"]
            if status == "accept":
                readable_bundle(root, bundle, retrieval)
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
        history[-1]["ticket"] = ticket
        save(root / "candidate.json", candidate)
        bundle = read(root / "candidate.json")
        if digest(bundle) != decision["candidate_sha256"]:
            raise ValueError("revision changed after application")
    report = {"status": status, "history": history, "qualification_credit": 0, "release": False,
              "accepted_sha256": digest(bundle) if status == "accept" else None}
    save(out / "outcome.json", report)
    return report
