"""Validate verbatim explanation targets before interpreting material findings."""
from briefgen.reviewer_v8 import sections_for


ANCHOR = (
    "\n\nFor every proposed MATERIAL line, first give TARGET|claim ID|the exact entire sentence "
    "from that claim in the brief; do not drop introductory condition phrases, qualifiers or "
    "contrast clauses. This line has the same case-ID prefix as the existing CHECK and MATERIAL lines. "
    "In the MATERIAL reason explain why the stated result fails at the literal scope of the TARGET. "
    "If it is conditional, use a counterexample in which the condition is actually satisfied, "
    "or identify a different missing premise that can change the result even under that condition. "
    "A counterexample that requires violating a stated condition does not make a valid conditional "
    "incorrect. A more explicit answer to a different, unconditional question is optional. "
    "Do not include TARGET lines for CLEAR or WITHHOLD."
)


def exact_claims(packet):
    return {f"{section['location']}[{index}]": sentence
            for section in sections_for({"content": packet["complete_brief"]})
            for index, sentence in enumerate(section["sentences"])}


def strip_targets(text, packet):
    claims = exact_claims(packet)
    anchors, rows, verdicts = {}, [], set()
    for line in text.strip().splitlines():
        if line.startswith("TARGET|"):
            _, loc, quote = line.split("|", 2)
            if loc in anchors or claims.get(loc) != quote.strip():
                raise ValueError("TARGET must quote the entire exact bound claim once")
            anchors[loc] = quote.strip()
        else:
            rows.append(line)
            if line.startswith("MATERIAL|"):
                _, loc, _ = line.split("|", 2)
                if loc not in anchors:
                    raise ValueError("MATERIAL must follow an exact TARGET")
                verdicts.add(loc)
    if set(anchors) != verdicts:
        raise ValueError("a TARGET had no material verdict")
    return "\n".join(rows), anchors
