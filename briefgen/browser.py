"""Bounded search, reading and citation loop adapted from Open Deep Research."""
from hashlib import sha256
import os
from pathlib import Path
import re

from .contracts import choices, digest, obj, read, save, seq, validate, EVIDENCE, verify_snapshots
from .web import open_page, search, sections

SKILL = Path(__file__).resolve().parents[1] / "skills/research/browser.md"
STRING = {"type": "string", "maxLength": 240}
KEEP = obj(section=STRING, requirements=seq(STRING, 1, 7), claim=STRING, rationale=STRING)
ACTION = obj(action=choices("search", "results", "next", "open", "find", "read", "index", "links", "progress",
                            "finish", "unsupported", "clarify", "no_progress"),
             value=STRING, keep=seq(KEEP, 0, 3), open_gaps=seq(STRING, 0, 7))
CLOSE = obj(action=choices("write", "limit", "unsupported", "clarify"), reason=STRING,
            open_gaps=seq(STRING, 0, 7))


def research(out, call, request, assignment, revision, feedback, prior=None):
    from .workflow import Stop

    store = out / "retrieval"
    store.mkdir(exist_ok=True)
    hits, docs, seen_sections, queries, attempted = {}, {}, {}, set(), set()
    sources = {row["id"]: row for row in prior["sources"]} if prior else {}
    evidence = [{**row, "requirements": list(row["requirements"])} for row in prior["passages"]] if prior else []
    support = []
    limits = {"searches": int(os.getenv("BRIEFGEN_SEARCH_LIMIT", "6")),
              "opens": int(os.getenv("BRIEFGEN_OPEN_LIMIT", "8")),
              "steps": int(os.getenv("BRIEFGEN_BROWSE_LIMIT", "14"))}
    required = {row["id"] for row in assignment["requirements"]}
    events = 0
    cached = {}
    pages = {}

    def transaction(action, value, run):
        nonlocal events
        if (action, value) in cached:
            return cached[action, value]
        events += 1
        path = store / f"r{revision}-{events:02}.json"
        if path.exists():
            saved = read(path)
            if (saved["action"], saved["input"]) != (action, value):
                raise ValueError("research checkpoint action changed")
            result = saved["result"]
        else:
            result = run()
            save(path, {"action": action, "input": value, "result": result})
        cached[action, value] = result
        return result

    def leads(rows):
        new = []
        for row in rows:
            url = row["url"]
            if url not in hits:
                hits[url] = {"id": f"h{len(hits) + 1}", **row}
                new.append(hits[url])
        return new

    def find_hits(query):
        key = " ".join(query.casefold().split())
        if not key or ("query", key) in queries or len(query) > 180:
            return {"error": "use a different short public query, or open an existing hit"}
        if len(queries) >= limits["searches"]:
            return {"error": "search limit reached; use existing hits or assess retained evidence"}
        queries.add(("query", key))
        result = transaction("web-search", query, lambda: search(query, "web"))
        primary = result["provider"]
        if not result.get("admitted"):
            result = transaction("web-wiki", query, lambda: search(query, "wiki"))
        added = leads(result.get("admitted", []))
        query_id = f"q{len(pages)+1}"
        pages[query_id] = query, result["provider"], result.get("next_page")
        return {"query": query, "primary": primary, "provider": result["provider"],
                "error": result.get("error"), "new_hits": added[:8],
                "additional_hits": max(0, len(added)-8),
                "next_provider_page": query_id if result.get("next_page") else None}

    def next_hits(query_id):
        query, provider, cursor = pages.get(query_id, (None, None, None))
        if not cursor:
            return {"error": "this search returned no further provider page"}
        if len(queries) >= limits["searches"]:
            return {"error": "search limit reached; use existing hits or assess retained evidence"}
        queries.add(("page", query_id, cursor["offset"]))
        result = transaction("web-next", f"{query_id}:{cursor['offset']}",
                             lambda: search(query, "wiki" if provider == "wikimedia" else "web", cursor))
        new = result.get("next_page")
        pages[query_id] = query, provider, new
        return {"query": query, "provider": result["provider"], "offset": cursor["offset"], "error": result.get("error"),
                "next_provider_page": query_id if new else None, "new_hits": leads(result.get("admitted", []))}

    def view(doc_id, number):
        page, spans = docs[doc_id]
        if not 1 <= number <= len(spans):
            return {"error": f"{doc_id} has sections 1 through {len(spans)}"}
        displayed = []
        for index in range(max(0, number - 2), min(len(spans), number + 1)):
            start, end = spans[index]
            label = f"{doc_id}.{index + 1}"
            quote = page["text"][start:end]
            seen_sections[label] = (doc_id, start, end, quote)
            displayed.append({"section": label, "text": quote})
        return {"page": page["page"], "sections": displayed}

    def open_hit(value):
        hit = next((row for row in hits.values() if row["id"] == value), None)
        if not hit or value in attempted:
            return {"error": "open an unused hit ID or read an existing document"}
        if len(attempted) >= limits["opens"]:
            return {"error": "document open limit reached; read opened documents or assess retained evidence"}
        attempted.add(value)
        page = transaction("document", hit["url"], lambda: open_page(hit["url"], store))
        if "error" in page:
            return page
        doc_id = f"d{revision}-{len(docs) + 1}"
        spans = list(sections(page["text"]))
        docs[doc_id] = page, spans
        if len(spans) <= 2:
            return {"document": doc_id, "truncation": page.get("truncation"), **view(doc_id, 1)}
        return document_index(doc_id, 0)

    def document_index(doc_id, offset):
        page, spans = docs[doc_id]
        return {"document": doc_id, "url": page["page"], "count": len(spans), "truncation": page.get("truncation"),
                "sections": [{"id": f"{doc_id}.{i+1}", "preview": page["text"][a:b].strip()[:110],
                              "start": a, "end": b, "headings": [h["text"] for h in page.get("headings", [])
                                                                if a <= h["start"] < b]}
                             for i, (a, b) in enumerate(spans[offset:offset+20], offset)],
                "next_offset": offset+20 if offset+20 < len(spans) else None}

    def choose(action, value):
        if action == "search":
            return find_hits(value)
        if action == "open":
            return open_hit(value)
        if action == "next":
            return next_hits(value)
        if action == "results":
            offset = int(value) if value.isdecimal() and len(value) <= 5 else 0
            return {"hits": list(hits.values())[offset:offset+8], "next_offset": offset+8
                    if offset+8 < len(hits) else None}
        doc_id, _, query = value.partition("." if action == "read" else ":")
        if doc_id not in docs:
            return {"error": "use an opened document ID"}
        page, spans = docs[doc_id]
        if action == "read" and not query:
            return view(doc_id, 1)
        if action == "read" and query.isdecimal() and len(query) <= 6:
            return view(doc_id, int(query))
        if action == "index":
            return document_index(doc_id, int(query) if query.isdecimal() and len(query) <= 5 else 0)
        if action == "find" and query.strip():
            hits_at = [hit.start() for hit in re.finditer(re.escape(query.strip()), page["text"], re.I)]
            matches = [i + 1 for i, (a, b) in enumerate(spans) if any(a <= h < b for h in hits_at)]
            return {"literal": query, "matching_sections": [f"{doc_id}.{i}" for i in matches[:15]],
                    "total_matches": len(hits_at), **(view(doc_id, matches[0]) if matches else {})}
        if action == "links":
            term = query.casefold()
            offset = int(query) if query.isdecimal() and len(query) <= 5 else 0
            rows = [{"url": url, "title": title, "snippet": f"linked from {page['page']}"}
                    for url, title in page["links"].items() if offset or term in (title + " " + url).casefold()]
            leads(rows[offset:offset+12])
            return {"links": [hits[row["url"]] for row in rows[offset:offset+12]],
                    "next_offset": offset+12 if offset+12 < len(rows) and (not query or offset) else None}
        return {"error": "use read d1-1.3, find d1-1:literal words, or links d1-1:keyword"}

    observation = find_hits(assignment["searches"][0])
    history, repeated = [], set()
    plan = {"open_gaps": [row["question"] for row in assignment["requirements"]]}
    for step in range(1, limits["steps"] + 1):
        packet = {"question": request["question"], "objective": request["objective"], "audience": request["audience"],
                  "scope": request["scope"], "requirements": assignment["requirements"], "feedback": list(feedback),
                  "remaining": {"searches": limits["searches"]-len(queries), "opens": limits["opens"]-len(attempted),
                                "steps": limits["steps"]+1-step},
                  "prior_actions": history, "recent_observation": observation,
                  "unused_hits": [row for row in hits.values() if row["id"] not in attempted][-8:],
                  "opened": {key: page["page"] for key, (page, _) in docs.items()},
                  "provider_pages_available": [key for key, (_, _, cursor) in pages.items() if cursor],
                  "kept_sections": [{"id": row["id"], "requirements": row["requirements"]} for row in evidence],
                  "unmapped": sorted(required - {req for row in evidence for req in row["requirements"]}),
                  "support_notes": support}
        plan = call(f"browse-{revision:02}-{step:02}", SKILL, packet, ACTION, 700)
        problems = []
        new_evidence = False
        span_limit = False
        for mark in plan["keep"]:
            label = mark["section"]
            if label not in seen_sections or set(mark["requirements"]) - required or not (
                    mark["claim"].strip() and mark["rationale"].strip()):
                problems.append(label)
                continue
            prior_row = next((row for row in evidence if row["id"] == label.replace(".", "-")), None)
            if prior_row:
                additional = sorted(set(mark["requirements"]) - set(prior_row["requirements"]))
                prior_row["requirements"].extend(additional)
                if mark not in support:
                    support.append(mark)
                if additional:
                    new_evidence = True
                continue
            if len(evidence) == 30:
                span_limit = True
                continue
            doc_id, start, end, quote = seen_sections[label]
            page, _ = docs[doc_id]
            sources.setdefault(doc_id, {"id": doc_id, "url": page["page"], "publisher": page["publisher"],
                                        "retrieved_at": page["retrieved"], "raw_sha256": page["sha256"],
                                        "text_sha256": sha256(page["text"].encode()).hexdigest()})
            evidence.append({"id": label.replace(".", "-"), "source_id": doc_id, "quote": quote,
                             "context": page["text"][max(0, start-180):end+180][:3000],
                             "start": start, "end": end, "requirements": mark["requirements"]})
            support.append(mark)
            new_evidence = True
        if problems and plan["action"] in {"finish", "unsupported", "clarify", "no_progress"}:
            observation = {"error": "keep must name a viewed section, a known requirement and the claim rationale",
                           "rejected_keeps": problems}
            continue
        if plan["action"] == "clarify" and plan["value"].strip():
            raise Stop("caller_input_required", plan["value"])
        if plan["action"] == "unsupported" and plan["value"].strip():
            raise Stop("unsupported_after_research", plan["value"])
        if plan["action"] == "no_progress" and plan["value"].strip():
            raise Stop("repeated_failure_without_progress", plan["value"])
        if plan["action"] == "finish":
            if not evidence:
                observation = {"error": "finish requires at least one source section",
                               "open_gaps": plan["open_gaps"]}
                continue
            break
        if plan["action"] == "progress":
            observation = {"progress": plan["value"], "open_gaps": plan["open_gaps"]}
            continue
        cursor = pages.get(plan["value"], (None, None, None))[2] if plan["action"] == "next" else None
        key = plan["action"], plan["value"], digest(evidence), digest(cursor)
        if key in repeated and not new_evidence:
            observation = {**observation, "repeated_action": f"{plan['action']} {plan['value']}",
                           "checkpoint": "Do not repeat this action. Try a different literal, section, link or query. "
                                         "If none can address the gap, explain why with no_progress."}
            history.append("repeat " + str(key[:2]))
            continue
        repeated.add(key)
        history.append(f"{plan['action']} {plan['value']}")
        observation = choose(plan["action"], plan["value"])
        if problems:
            observation["rejected_keeps"] = problems
            observation["keep_error"] = "Only previously displayed sections can be retained; retry after reading."
        if span_limit:
            observation["span_limit"] = "No more evidence sections can be retained; assess those already retained."
        if step == 8:
            observation["checkpoint"] = "State what was learned, remaining gaps and next distinct action using progress."
    else:
        closed = call(f"browse-close-{revision:02}", SKILL.with_name("browser-close.md"),
                      {"request": request, "requirements": assignment["requirements"], "sources": list(sources.values()),
                       "retained": [{key: value for key, value in row.items() if key != "context"} for row in evidence],
                       "last_open_gaps": plan["open_gaps"], "actions": history}, CLOSE, 500)
        save(out / f"browser-close-{revision:02}.json", closed)
        if closed["action"] == "clarify":
            raise Stop("caller_input_required", closed["reason"])
        if closed["action"] == "unsupported":
            raise Stop("unsupported_after_research", closed["reason"])
        if closed["action"] != "write" or not evidence:
            raise Stop("resource_limit_reached", closed["reason"])
        plan = closed
    pack = {"schema_version": "EvidencePack/1", "request_sha256": digest(request),
            "assignment_sha256": digest(assignment), "sources": list(sources.values()),
            "passages": evidence, "material": request["material"]}
    validate(EVIDENCE, pack)
    verify_snapshots(pack, store)
    save(out / f"evidence-{revision:02}.json", pack)
    save(out / f"support-{revision:02}.json", {"support_notes": support, "open_gaps": plan["open_gaps"],
                                              "unmapped": sorted(required - {req for row in evidence for req in row["requirements"]}),
                                              "limits": limits, "disposition": plan["action"]})
    return pack
