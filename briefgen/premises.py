"""Check a consequential presupposition without answering an open request."""
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from .contracts import TEXT, choices, digest, obj, read, save, seq


SKILLS = Path(__file__).resolve().parents[1] / "skills/evaluate/v3"
SCREEN = obj(
    decision=choices("continue", "clarify", "verify"),
    field=choices("question", "objective", "takeaway", "scope", "material"),
    anchor={"type": "string"},
    premise={"type": "string"},
    clarification={"type": "string"},
    searches=seq(TEXT, 0, 2),
    optional_unverified=seq(TEXT, 0, 4),
)
JUDGMENT = obj(
    status=choices("supported", "contradicted", "unresolved"),
    evidence_quote={"type": "string"},
    reason=TEXT,
    proposed_question={"type": "string"},
    material_change={"type": "boolean"},
)
ABSOLUTE_PREMISE = re.compile(r"\b(?:always|never|identical at every|cannot possibly|all .*? are)\b", re.I)
AUXILIARY = r"(?:does|do|did|is|are|has|have|can|should|will)"


def absolute_question(request):
    question = request["question"]
    return question if re.match(r"^\s*why\b", question, re.I) and ABSOLUTE_PREMISE.search(question) else None


def unresolved_reference(request):
    """Catch bare deictic requests when the stated objective cannot resolve them."""
    if request["scope"] or request["material"] or request["takeaway"]:
        return None
    question = request["question"].strip().casefold().rstrip("?.!")
    objective = request["objective"].strip().casefold().rstrip("?.!")
    bare_topic = re.fullmatch(r"(?:explain|describe|teach|show) (?:the )?(?:sound|effect|result|process|mechanism|change)",
                              question)
    unbound_object = re.fullmatch(r"(?:how|why|what) (?:does|did|is|can|could|will) "
                                  r"(?:it|this|that|the device|the object|the process)\b[^.]*", question)
    missing_goal_referent = re.fullmatch(
        r"(?:explain|describe|teach|show) (?:its (?:effect|mechanism|purpose)|"
        r"(?:why|how) (?:it|this|that) (?:changes?|works?|happens?)|the mechanism)", objective)
    if (bare_topic or unbound_object) and missing_goal_referent:
        return "Which specific object, event, or effect should the viewer understand?"
    return None


def neutral_question(text):
    """Offer a question about whether a presupposition is true, without changing it to an answer."""
    match = re.fullmatch(rf"\s*why\s+({AUXILIARY}\b[^?]+\?)\s*", text, re.I)
    return match[1][0].upper() + match[1][1:] if match else None


def unanchored_open_question(request):
    return (not request["scope"] and not request["takeaway"]
            and all(row["status"] == "lead" for row in request["material"])
            and re.fullmatch(rf"\s*{AUXILIARY}\b[^?]+\?\s*", request["question"], re.I) is not None)


def screen(out, call, request, broker, passage_candidates, *, version="v3"):
    modern = version in {"v5", "v6", "v7", "v8"}
    if version in {"v6", "v7", "v8"} and (clarification := unresolved_reference(request)):
        save(out / "intake-reference-gap.json", {"question": request["question"],
                                                 "objective": request["objective"], "clarification": clarification})
        return "needs_input", clarification
    skills = SKILLS.parent / ("v4" if modern else version)
    verdict = call("intake-screen", skills / "screen.md", request, SCREEN, 1000)
    if modern and (absolute := absolute_question(request)):
        words = re.sub(r"(?i)\b(?:why|does|is|are|always|never|identical|every|than|the|at|a)\b", " ", absolute)
        neutral_query = " ".join(words.rstrip("?").split())
        verdict = {**verdict, "decision": "verify", "field": "question", "anchor": absolute,
                   "premise": "The absolute assertion implicit in this question: " + absolute,
                   "searches": [neutral_query]}
        save(out / "intake-absolute-presupposition.json", verdict)
    disposition = verdict["decision"]
    if disposition == "continue":
        return None
    if disposition == "clarify":
        if not verdict["clarification"].strip():
            raise ValueError("intake clarification omitted the caller decision")
        return "needs_input", verdict["clarification"]
    field = request[verdict["field"]]
    if verdict["field"] == "material":
        field = [row["text"] for row in field]
    values = field if isinstance(field, list) else [field]
    anchor = verdict["anchor"]
    if not anchor.strip() or not any(anchor in (text or "") for text in values):
        if version == "v8" and unanchored_open_question(request):
            save(out / "intake-unsubstantiated-presupposition.json", {"screen": verdict,
                                                                     "disposition": "defer_to_assignment_evaluator"})
            return None
        raise ValueError("intake premise does not identify a literal request span")
    if not verdict["premise"].strip() or not verdict["searches"]:
        raise ValueError("intake premise verification requires an explicit claim and public search terms")

    store = out / "intake-retrieval"
    store.mkdir(exist_ok=True)
    events, pages, windows = [], {}, []
    if version == "v4" or modern:
        allowed = json.loads(os.getenv("DAILY_PUBLISHERS", "{}"))
        for entered in request["material"]:
            if entered["status"] == "lead":
                for url in re.findall(r"https://[^\s<>\])]+", entered["text"]):
                    if urlsplit(url).hostname in allowed:
                        pages.setdefault(url, {"url": url, "origin": entered["id"]})

    def lookup(action, arg):
        path = store / f"{len(events)+1:02d}.json"
        if not path.exists():
            save(path, {"action": action, "input": arg, "result": broker(action, arg, store)})
        receipt = read(path)
        if (receipt["action"], receipt["input"]) != (action, arg):
            raise ValueError("intake retrieval changed during resume")
        response = receipt["result"]
        events.append({"action": action, "input": arg, "error": response.get("error")})
        return response

    assignment = {"requirements": [{"id": "premise", "question": verdict["premise"]}],
                  "searches": verdict["searches"]}
    for provider in ("publisher-index", "wikimedia", "crossref", "brave"):
        result = lookup(provider, " ".join(verdict["searches"]) if provider == "publisher-index" else verdict["searches"][0])
        for page in result.get("pages", []):
            pages.setdefault(page["url"], page)
    if not pages and (version == "v4" or modern):
        extra = lookup("publisher-index", verdict["searches"][0])
        for page in extra.get("pages", []):
            pages.setdefault(page["url"], page)
    if not pages:
        save(out / "intake-premise-evidence.json", {"screen": verdict, "receipts": events})
        return ("premise_unresolved" if any(x["error"] is None for x in events) else "research_unavailable",
                "Could not verify this consequential premise in live sources: " + verdict["premise"])
    for url in list(pages)[:3]:
        result = lookup("document", url)
        if "text" not in result:
            continue
        for passage in passage_candidates(result["text"], assignment, diversify=True)[:8 if modern else 5]:
            windows.append({"url": result["page"], "quote": passage["quote"],
                            "raw_sha256": result["sha256"], "offset": passage["offset"]})
    if not windows:
        save(out / "intake-premise-evidence.json", {"screen": verdict, "receipts": events})
        return "premise_unresolved", "No opened document corroborated or contradicted: " + verdict["premise"]
    judgment = call("intake-premise-verify", SKILLS / "verify.md",
                    {"request": request, "premise": verdict["premise"], "passages": windows},
                    JUDGMENT, 1000)
    quote = judgment["evidence_quote"].strip()
    supporting = [row for row in windows if quote and quote in row["quote"]]
    save(out / "intake-premise-evidence.json", {"screen": verdict, "judgment": judgment,
                                              "supporting_passages": supporting,
                                              "receipt_sha256": digest(events), "receipts": events})
    if judgment["status"] == "supported" and supporting:
        return None
    if judgment["status"] == "contradicted" and supporting:
        if version in {"v7", "v8"} and verdict["field"] == "question":
            proposed = neutral_question(request["question"])
            if proposed:
                save(out / "intake-reformulation.json", {"question": proposed, "preserves_other_fields": True,
                                                        "requires_new_intake": True})
                return ("premise_correction_required",
                        f"The opened evidence contradicts the question's premise. "
                        f"Suggested open question: {proposed}")
        correction = judgment["proposed_question"].strip()
        if correction and not judgment["material_change"]:
            return "premise_correction_required", f'{judgment["reason"]} Suggested question: {correction}'
        return "needs_input", judgment["reason"] + " Which learning objective should the corrected request preserve?"
    return "premise_unresolved", "The opened passages did not resolve: " + verdict["premise"]
