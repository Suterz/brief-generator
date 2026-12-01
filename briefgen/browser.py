"""Bounded search, reading and citation loop adapted from Open Deep Research."""
from hashlib import sha256
from pathlib import Path
import re

from .contracts import choices, digest, obj, read, save, seq, validate, EVIDENCE, verify_snapshots
from .web import open_page, search, sections

SKILL = Path(__file__).resolve().parents[1] / "skills/research/browser.md"
STRING = {"type": "string", "maxLength": 240}
ACTION = obj(action=choices("search", "open", "find", "read", "links", "finish"),
             value=STRING, keep=seq(STRING, 0, 3))


def research(out, call, request, assignment, revision, feedback):
    store = out / "retrieval"
    store.mkdir(exist_ok=True)
    hits, docs, seen_sections, queries, attempted = {}, {}, {}, set(), set()
    sources, evidence = {}, []
    events = 0

    def transaction(action, value, run):
        nonlocal events
        events += 1
        path = store / f"r{revision}-{events:02}.json"
        if path.exists():
            saved = read(path)
            if (saved["action"], saved["input"]) != (action, value):
                raise ValueError("research checkpoint action changed")
            return saved["result"]
        result = run()
        save(path, {"action": action, "input": value, "result": result})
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
        if not key or key in queries or len(queries) == 5 or len(query) > 180:
            return {"error": "use a different short public query, or open an existing hit"}
        queries.add(key)
        result = transaction("web-search", query, lambda: search(query, "web"))
        primary = result["provider"]
        if not result.get("admitted"):
            result = transaction("web-wiki", query, lambda: search(query, "wiki"))
        return {"query": query, "primary": primary, "provider": result["provider"],
                "error": result.get("error"), "new_hits": leads(result.get("admitted", [])[:8])}

    keywords = set(re.findall(r"[a-z]{4,}", request["question"].casefold() + " " + request["objective"].casefold()))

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
        if not hit or value in attempted or len(attempted) >= 7:
            return {"error": "open an unused hit ID (maximum seven opens)"}
        attempted.add(value)
        page = transaction("document", hit["url"], lambda: open_page(hit["url"], store))
        if "error" in page:
            return page
        doc_id = f"d{len(docs) + 1}"
        spans = list(sections(page["text"]))
        docs[doc_id] = page, spans
        number = max(range(len(spans)), key=lambda i: len(keywords & set(
            re.findall(r"[a-z]{4,}", page["text"][slice(*spans[i])].casefold())))) + 1
        return {"document": doc_id, **view(doc_id, number)}

    def choose(action, value):
        if action == "search":
            return find_hits(value)
        if action == "open":
            return open_hit(value)
        doc_id, _, query = value.partition(":" if action != "read" else ".")
        if doc_id not in docs:
            return {"error": "use an opened document ID"}
        page, spans = docs[doc_id]
        if action == "read" and query.isdecimal() and len(query) <= 6:
            return view(doc_id, int(query))
        if action == "find" and query.strip():
            term = query.strip().casefold()
            matches = [i + 1 for i, (a, b) in enumerate(spans) if term in page["text"][a:b].casefold()]
            return {"matches": matches[:15], **(view(doc_id, matches[0]) if matches else {})}
        if action == "links":
            term = query.casefold()
            rows = [{"url": url, "title": title, "snippet": f"linked from {page['page']}"}
                    for url, title in page["links"].items() if term in (title + " " + url).casefold()
                    and (query or url.split("/")[2] != page["page"].split("/")[2])]
            return {"new_hits": leads(rows[:12])}
        return {"error": "use read d1.3, find d1:literal words, or links d1:keyword"}

    observation = find_hits(assignment["searches"][0])
    history = []
    for step in range(1, 15):
        packet = {"question": request["question"], "objective": request["objective"], "audience": request["audience"],
                  "scope": request["scope"], "requirements": assignment["requirements"], "feedback": list(feedback),
                  "remaining": {"searches": 5-len(queries), "opens": 7-len(attempted), "steps": 15-step},
                  "prior_actions": history, "recent_observation": observation,
                  "unused_hits": [row for row in hits.values() if row["id"] not in attempted][-18:],
                  "opened": {key: page["page"] for key, (page, _) in docs.items()},
                  "kept_sections": [row["id"] for row in evidence]}
        plan = call(f"browse-{revision:02}-{step:02}", SKILL, packet, ACTION, 380)
        for label in dict.fromkeys(plan["keep"]):
            if label not in seen_sections or any(row["id"] == label.replace(".", "-") for row in evidence):
                continue
            if len(evidence) == 7:
                break
            doc_id, start, end, quote = seen_sections[label]
            page, _ = docs[doc_id]
            sources.setdefault(doc_id, {"id": doc_id, "url": page["page"], "publisher": page["publisher"],
                                        "retrieved_at": page["retrieved"], "raw_sha256": page["sha256"],
                                        "text_sha256": sha256(page["text"].encode()).hexdigest()})
            evidence.append({"id": label.replace(".", "-"), "source_id": doc_id, "quote": quote,
                             "context": page["text"][max(0, start-180):end+180][:3000],
                             "start": start, "end": end, "requirements": [r["id"] for r in assignment["requirements"]]})
        if plan["action"] == "finish":
            break
        history.append(f"{plan['action']} {plan['value']}")
        observation = choose(plan["action"], plan["value"])
    if not evidence:
        from .workflow import Stop

        raise Stop("insufficient_evidence", "No opened section was retained as relevant evidence.")
    pack = {"schema_version": "EvidencePack/1", "request_sha256": digest(request),
            "assignment_sha256": digest(assignment), "sources": list(sources.values()),
            "passages": evidence, "material": request["material"]}
    validate(EVIDENCE, pack)
    verify_snapshots(pack, store)
    save(out / f"evidence-{revision:02}.json", pack)
    return pack
