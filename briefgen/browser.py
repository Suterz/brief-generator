"""Bounded search, reading and citation loop adapted from Open Deep Research."""
from hashlib import sha256
from pathlib import Path
import re

from .contracts import (WEB_EVIDENCE, WEB_PADDING, available_ids, choices, digest, index_evidence, obj, read, save,
                        seq, validate, verify_snapshots)
from .web import open_page, search, sections

SKILL = Path(__file__).resolve().parents[1] / "skills/research/browser.md"
STRING = {"type": "string", "maxLength": 240}
KEEP = obj(section=STRING, requirements=seq(STRING, 1, 7), claim=STRING, rationale=STRING)
NEXT_SECTION = re.compile(r"\bnext section\b", re.I)
NAMED_SECTION = re.compile(r"""^read\s+(?:the\s+)?(.{1,80}?)\s+section\b""", re.I)
ACTION = obj(action=choices("search", "results", "next", "open", "find", "read", "index", "links", "progress",
                              "finish_and_write", "unsupported", "clarify", "no_progress"),
              value=STRING, keep=seq(KEEP, 0, 3), open_gaps=seq(STRING, 0, 7))


def saved_transactions(store, revision):
    for path in sorted(store.glob("r*-*.json")):
        match = re.fullmatch(r"r(\d+)-(\d+)\.json", path.name)
        if match and int(match[1]) < revision:
            yield read(path)


def saved_documents(store, transactions):
    """Return previously opened pages whose raw bytes are still available."""
    pages = {}
    for record in transactions:
        if record["action"] != "document":
            continue
        page = record["result"]
        raw_hash = page.get("sha256", "")
        if not re.fullmatch(r"[0-9a-f]{64}", raw_hash) or not page.get("text"):
            continue
        raw = store / f"{raw_hash}.raw"
        if raw.is_file() and sha256(raw.read_bytes()).hexdigest() == raw_hash:
            pages.setdefault((page["page"], raw_hash), page)
    return pages.values()


def passage_preview(passage):
    return {"id": passage["id"], "requirements": passage["requirements"], "preview": passage["quote"][:220]}


def research(out, call, request, assignment, revision, feedback, prior=None, source_checkpoint=None):
    from .workflow import Stop

    store = out / "retrieval"
    store.mkdir(exist_ok=True)
    hits, docs, seen_sections, queries, attempted = {}, {}, {}, set(), set()
    sources = {row["id"]: row for row in prior["sources"]} if prior else {}
    evidence = [{**row, "requirements": list(row["requirements"])} for row in prior["passages"]] if prior else []
    caller, evidence_ids, _ = index_evidence(request["material"], evidence)
    # Section dN-M.K always becomes passage dN-M-K. Reserve the entire
    # document number before exposing any of its section labels.
    reserved = {k.rpartition("-")[0] for k in caller.keys() | evidence_ids.keys()}
    documents = available_ids(f"d{revision}", sources.keys() | reserved)
    retained = {}
    for row in evidence:
        source = sources[row["source_id"]]
        retained.setdefault((source["url"], source["raw_sha256"], row["start"], row["end"]), row)
    support = []
    required = {row["id"] for row in assignment["requirements"]}
    events = 0
    cached = {}
    pages = {}
    archived = list(saved_transactions(store, revision)) if revision > 1 else []
    restored = list(saved_documents(store, archived))
    for page in restored:
        docs[next(documents)] = page, list(sections(page["text"]))

    def evidence_pack():
        pack = {"schema_version": "EvidencePack/1", "request_sha256": digest(request),
                "assignment_sha256": digest(assignment), "sources": list(sources.values()),
                "passages": evidence, "material": request["material"]}
        validate(WEB_EVIDENCE, pack)
        verify_snapshots(pack, store)
        return pack

    def checkpoint(reason, **details):
        partial = evidence_pack()
        save(out / f"partial-evidence-{revision:02}.json", partial)
        save(out / f"research-interruption-{revision:02}.json", {
            "status": "interrupted", "resumable": True, "reason": reason,
            "partial_evidence_sha256": digest(partial), **details,
        })
        raise Stop("interrupted", reason)

    def restored_id(label):
        if label in docs or label not in sources:
            return label
        saved = sources[label]
        matches = [key for key, (page, _) in docs.items()
                   if (page["page"], page["sha256"]) == (saved["url"], saved["raw_sha256"])]
        return matches[0] if len(matches) == 1 else label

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
        if not key:
            return {"error": "search needs a nonempty public query"}
        limit = STRING["maxLength"]
        if len(query) > limit:
            return {"error": "query exceeds the browser argument limit", "characters": len(query), "limit": limit}
        if ("query", key) in queries:
            return {"error": "this search query already ran; use results or next, open a hit, or change the query"}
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
        lookup = {row["id"]: row for row in hits.values()}
        labels = {value} if value in lookup else set(re.findall(r"(?<![\w.-])h[0-9]+(?![\w.-])", value))
        rejection = None
        if len(labels) != 1:
            rejection = {"error": "open needs exactly one hit ID", "received_ids": sorted(labels)}
        else:
            value = labels.pop()
            if value not in lookup or value in attempted:
                rejection = {"error": "hit already opened" if value in attempted else "unknown hit ID",
                             "received_id": value}
        if rejection:
            unused = [row for key, row in lookup.items() if key not in attempted]
            return {**rejection,
                    "available_hit_ids": [row["id"] for row in unused],
                    "available_hits": [{key: row[key] for key in ("id", "title", "url")} for row in unused[:8]],
                    "more_hits": "use results with an offset to inspect further hits" if len(unused) > 8 else None}
        hit = lookup[value]
        attempted.add(value)
        page = transaction("document", hit["url"], lambda: open_page(hit["url"], store))
        if "error" in page:
            return page
        doc_id = next(documents)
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
        if action == "read":
            labels = set(re.findall(r"(?<![\w.-])d[0-9]+-[0-9]+(?:\.[0-9]+)?(?![\w.-])", value))
            labels -= {label.partition(".")[0] for label in labels if "." in label}
            if not labels and len(docs) == 1 and re.search(r"\bthe opened\b", value, re.I):
                labels = set(docs)
            if len(labels) != 1:
                return {"error": "read needs exactly one opened document ID or section ID",
                        "received_ids": sorted(labels), "available_document_ids": list(docs),
                        "example": f"{next(iter(docs))}.1" if docs else None}
            label = labels.pop()
            requested, _, section = label.partition(".")
            doc_id = restored_id(requested)
            if doc_id not in docs:
                return {"error": "unknown document ID", "received_id": doc_id,
                        "available_document_ids": list(docs)}
            if not section:
                ordinal = re.search(r"\b" + re.escape(requested) + r"\s+section\s+([0-9]+)\b", value, re.I)
                if ordinal:
                    section = ordinal[1]
                elif NEXT_SECTION.search(value):
                    section = next((str(i) for i in range(1, len(docs[doc_id][1]) + 1)
                                    if f"{doc_id}.{i}" not in seen_sections), None)
                    if section is None:
                        return {"error": "all sections of this document have been displayed", "document": doc_id}
                else:
                    section = "1"
                    if named := NAMED_SECTION.match(value):
                        heading = named[1].strip("\"'").casefold()
                        page, spans = docs[doc_id]
                        headings = page.get("headings", [])
                        selected = [row for row in headings if row["text"].casefold() == heading]
                        if not selected and "/" in heading:
                            parts = {part.strip() for part in heading.split("/")}
                            selected = [row for row in headings if row["text"].casefold() in parts]
                        matches = {i: [row["text"] for row in selected if start <= row["start"] < end]
                                   for i, (start, end) in enumerate(spans, 1)}
                        matches = {i: titles for i, titles in matches.items() if titles}
                        if len(matches) == 1:
                            section = str(next(iter(matches)))
                        elif len(matches) > 1:
                            return {"error": "heading matches more than one section",
                                    "available_sections": [{"id": f"{doc_id}.{i}", "headings": titles}
                                                           for i, titles in matches.items()]}
            if len(section) > 6:
                return {"error": "section number is out of range", "document": doc_id}
            return view(doc_id, int(section))
        doc_id, _, query = value.partition(":")
        if action == "find" and doc_id not in docs:
            labels = set(re.findall(r"(?<![\w.-])d[0-9]+-[0-9]+(?![\w.-])", value))
            literals = {literal for _, literal in re.findall(r"""\bfor\s+(["'])([^"']+)\1""", value, re.I)}
            if len(labels) == len(literals) == 1:
                doc_id, query = next(iter(labels)), next(iter(literals))
        doc_id = restored_id(doc_id)
        if doc_id not in docs:
            first = next(iter(docs), None)
            example = {"find": f"{first}:literal text", "index": f"{first}:0", "links": f"{first}:keyword"}
            return {"error": "use an opened document ID",
                    "available_documents": [{"id": label, "url": page["page"]}
                                            for label, (page, _) in docs.items()],
                    "example": example.get(action) if first else None}
        page, spans = docs[doc_id]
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

    if prior is None and archived:
        for record in archived:
            if record["action"] in {"web-search", "web-wiki", "web-next"}:
                leads(record["result"].get("admitted", []))
    if restored or hits:
        observation = {"saved_documents": [{"id": label, "url": page["page"]}
                                           for label, (page, _) in docs.items()]}
        if hits:
            observation["saved_hits"] = list(hits.values())[:8]
        if source_checkpoint:
            start, end = source_checkpoint["start"], source_checkpoint["end"]
            for label, (page, spans) in docs.items():
                if (page["page"], page["sha256"]) != (source_checkpoint["url"], source_checkpoint["raw_sha256"]):
                    continue
                if not 0 <= start < end <= len(page["text"]) or page["text"][start:end] != source_checkpoint["quote"]:
                    break
                number = next((i for i, (a, b) in enumerate(spans, 1) if a <= start < end <= b), None)
                if number is not None:
                    observation.update(view(label, number))
                    observation["checkpoint_section"] = f"{label}.{number}"
                break
            if "checkpoint_section" not in observation:
                observation["checkpoint_error"] = "The audit pointer did not bind to one section of the saved text."
        observations = {}
    else:
        query = assignment["searches"][0]
        observation = find_hits(query)
        observations = {("search", query, None): observation}
    history = []
    sent_packets = set()
    stalled_commands = set()
    plan = {"open_gaps": []}
    step = 0
    while True:
        step += 1
        packet = {"question": request["question"], "objective": request["objective"], "audience": request["audience"],
                  "scope": request["scope"], "requirements": assignment["requirements"], "feedback": list(feedback),
                  "prior_actions": history[-12:], "recent_observation": observation,
                  "last_open_gaps": plan["open_gaps"],
                  "unused_hits": [row for row in hits.values() if row["id"] not in attempted][-8:],
                  "opened": {key: page["page"] for key, (page, _) in docs.items()},
                  "provider_pages_available": [key for key, (_, _, cursor) in pages.items() if cursor],
                  "kept_sections": [passage_preview(row) for row in evidence],
                  "unmapped": sorted(required - {req for row in evidence for req in row["requirements"]}),
                  "support_notes": support[-12:]}
        packet_hash = digest(packet)
        model_call = f"browse-{revision:02}-{step:02}"
        if packet_hash in sent_packets:
            checkpoint("identical research input would repeat a cached model call", next_call=model_call,
                       input_sha256=packet_hash)
        sent_packets.add(packet_hash)
        try:
            plan = call(model_call, SKILL, packet, ACTION, 700)
        except RuntimeError as error:
            if "exceeds the available context size" in str(error):
                checkpoint(str(error), next_call=model_call, input_sha256=packet_hash)
            raise
        if plan["action"] in {"clarify", "unsupported", "no_progress"} and plan["value"].strip():
            disposition = {"clarify": "caller_input_required", "unsupported": "unsupported_after_research",
                           "no_progress": "repeated_failure_without_progress"}[plan["action"]]
            save(out / f"research-stop-{revision:02}.json", {
                "model_call": model_call, "status": disposition, **plan,
            })
            raise Stop(disposition, plan["value"])
        problems = []
        for mark in plan["keep"]:
            label = mark["section"]
            requirements = set(mark["requirements"])
            if requirements - required or not (mark["claim"].strip() and mark["rationale"].strip()):
                problems.append(label)
                continue
            if label not in seen_sections:
                saved = evidence_ids.get(label.replace(".", "-"))
                if saved and requirements <= set(saved["requirements"]):
                    continue
                problems.append(label)
                continue
            doc_id, start, end, quote = seen_sections[label]
            page, _ = docs[doc_id]
            identity = page["page"], page["sha256"], start, end
            prior_row = retained.get(identity)
            if prior_row:
                additional = sorted(set(mark["requirements"]) - set(prior_row["requirements"]))
                prior_row["requirements"].extend(additional)
                canonical_section = ".".join(prior_row["id"].rsplit("-", 1))
                canonical_mark = {**mark, "section": canonical_section}
                if canonical_mark not in support:
                    support.append(canonical_mark)
                continue
            sources.setdefault(doc_id, {"id": doc_id, "url": page["page"], "publisher": page["publisher"],
                                         "retrieved_at": page["retrieved"], "raw_sha256": page["sha256"],
                                         "text_sha256": sha256(page["text"].encode()).hexdigest()})
            retained[identity] = {"id": label.replace(".", "-"), "source_id": doc_id, "quote": quote,
                                  "context": page["text"][max(0, start-WEB_PADDING):end+WEB_PADDING][:3000],
                                  "start": start, "end": end, "requirements": list(mark["requirements"])}
            evidence.append(retained[identity])
            evidence_ids[retained[identity]["id"]] = retained[identity]
            support.append(mark)
        if problems and plan["action"] == "finish_and_write":
            observation = {"error": "keep must name a viewed section, a known requirement and the claim rationale",
                           "rejected_keeps": problems}
            continue
        if plan["action"] == "finish_and_write":
            break
        if plan["action"] == "progress":
            observation = {"progress": plan["value"], "open_gaps": plan["open_gaps"]}
            continue
        cursor = None
        if plan["action"] == "next":
            cursor = pages.get(plan["value"], (None, None, None))[2]
        elif plan["action"] == "read" and NEXT_SECTION.search(plan["value"]):
            cursor = sorted(seen_sections)
        key = plan["action"], plan["value"], digest(cursor) if cursor is not None else None
        history.append(f"{plan['action']} {plan['value']}")
        if key in observations and plan["action"] in {"search", "open", "read", "find", "index"}:
            observation = {**observations[key], "already_observed": True}
        else:
            observation = choose(plan["action"], plan["value"])
            if not observation.get("error"):
                observations[key] = observation.copy()
        if observation.get("error") or observation.get("already_observed"):
            state = digest({"hits": list(hits), "documents": list(docs), "attempted": sorted(attempted),
                            "evidence": evidence, "support": support, "observation": observation})
            stalled = key, state
            if stalled in stalled_commands:
                reason = ("same rejected browser command against unchanged state" if observation.get("error")
                          else "same browser observation with no new evidence or support")
                checkpoint(reason, model_call=model_call, action=plan, observation=observation)
            stalled_commands.add(stalled)
        if problems:
            observation["rejected_keeps"] = problems
            observation["keep_error"] = "Only previously displayed sections can be retained; retry after reading."
    pack = evidence_pack()
    save(out / f"evidence-{revision:02}.json", pack)
    save(out / f"support-{revision:02}.json", {"support_notes": support, "open_gaps": plan["open_gaps"],
                                              "unmapped": sorted(required - {req for row in evidence for req in row["requirements"]}),
                                               "disposition": plan["action"], "reason": plan["value"],
                                               "model_call": model_call})
    return pack
