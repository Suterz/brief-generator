"""Prepare controlled authoring comparisons from authenticated synthesis requests, without inference."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.educational_quality import ACTIVE_MANIFEST, ACTIVE_SHA, check_manifest
from briefgen.review_bundle import bind
from briefgen.runtime import generation_schema, sha
from briefgen.semantic import SYNTH, bundle_for, make_brief, prompt_passage
from briefgen.workflow import numbered_content, numbered_content_schema
from scripts.research_benchmark_scope import check_active_packet
from scripts.research_q8_audit import upstream
from scripts.research_q8_capture import body
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_json_repair import decode


ORIGINALS = "5e3738a40f80ea0841cf4059a7f60541e367e3baab33572d302ad7c6a5c18444"
STUDIES = {"summary": ("02", "05", "08", "12", "16", "28"),
           "context": ("28", "14", "15", "18")}
SKILL = SYNTH / "web.md"


def variant(packet, arm):
    """Keep the source quotes, declared evidence, request, unresolved gaps and schema constant."""
    result = deepcopy(packet)
    if arm == "control":
        return result
    if arm == "summary":
        result["support_notes"] = []
    elif arm == "context":
        result["navigation_only"] = {r["id"]: {k: r.pop(k) for k in ("before_quote", "after_quote")}
                                     for r in result["passages"]}
    else:
        raise ValueError("unknown authoring comparison")
    return result


def request(packet, arm):
    check_active_packet(packet)
    data = variant(packet, arm)
    schema = json.loads(canonical(numbered_content_schema(data, web=True)))
    messages = [{"role": "system", "content": SKILL.read_text()},
                {"role": "user", "content": canonical(data).decode()}]
    return body(messages, schema=schema, seed=437)


def check_source(bundle, packet):
    check_active_packet(packet)
    if (packet["request"] != bundle["request"] or packet["requirements"] != bundle["assignment"]["requirements"]
            or packet["sources"] != bundle["evidence"]["sources"]
            or packet["passages"] != [prompt_passage(r) for r in bundle["evidence"]["passages"]]):
        raise ValueError("archived synthesis does not correspond to the verified sources")


def source_bundle(root, active, path):
    topic = path.parent.name
    if topic not in set().union(*STUDIES.values()):
        raise ValueError("outside the unsealed authoring study")
    directory = root / (active["accepted"] | active["flawed"])[topic]
    bundle = read(directory / "bundle.json")
    bind(bundle, directory / "retrieval")
    before = read(path)
    packet, call, schema = (before[k] for k in ("packet", "call", "schema"))
    check_source(bundle, packet)
    if (digest(packet) != call["input_sha256"] or digest(schema) != call["schema_sha256"]
            or digest(generation_schema(schema)) != call["generation_schema_sha256"]):
        raise ValueError("archived synthesis request changed")
    return bundle, packet, call


def recover(bundle, retrieval, packet, final):
    """Use the verified original packet for the common schema. Preserve the submitted generation."""
    check_source(bundle, packet)
    output = decode(final, numbered_content_schema(packet, web=True))
    content = numbered_content(output, mechanical_only=True)
    brief = make_brief(bundle["request"], bundle["evidence"], content, 1)
    if brief["content"] != content:
        raise ValueError("generation would require silent normalization")
    candidate = bundle_for(bundle["request"], bundle["assignment"], bundle["evidence"], brief)
    bind(candidate, retrieval)
    return candidate


def preflight(root, originals, tokenizer):
    active = read(ACTIVE_MANIFEST)
    check_manifest(active)
    if digest(active) != ACTIVE_SHA or digest(index_files(originals)) != ORIGINALS:
        raise ValueError("original input inventory changed")
    paths = {p.parent.name: p for p in originals.glob("*/*/synthesize-01.input.json")}
    if paths.keys() != set().union(*STUDIES.values()):
        raise ValueError("unexpected authoring inventory")
    cases, comparisons, renders = {}, {}, {}
    for arm, topics in STUDIES.items():
        for topic in topics:
            bundle, packet, call = source_bundle(root, active, paths[topic])
            control, treatment = request(packet, "control"), request(packet, arm)
            if control["response_format"] != treatment["response_format"]:
                raise ValueError("different schema in paired authoring requests")
            same = control == treatment
            if same != (arm == "summary" and not packet["support_notes"]):
                raise ValueError("unexpected intervention on an unchanged control")
            for job in (control, treatment):
                if digest(job) not in renders:
                    renders[digest(job)] = offline_render(tokenizer, job)
            cases[topic] = {"input_sha256": digest(packet), "bundle_sha256": digest(bundle),
                            "support_notes": len(packet["support_notes"]),
                            "same_skill_as_original": call["skill_sha256"] == sha(SKILL),
                            "same_generation_schema_as_original":
                                call["generation_schema_sha256"] == digest(control["response_format"]["json_schema"]["schema"])}
            comparisons[f"{arm}/{topic}"] = {"control": digest(control), "treatment": digest(treatment), "same": same}
    return {"protocol": "AuthorInputs/1", "skill_sha256": sha(SKILL), "originals": ORIGINALS, "cases": cases,
            "comparisons": comparisons, "renders": renders, "qualification_credit": 0, "inference_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--originals", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = preflight(args.root, args.originals, upstream(args.tokenizer))
    if args.out:
        if args.out.exists():
            if read(args.out) != result:
                raise ValueError("different authoring inputs")
        else:
            first_write(args.out, result)
    print(digest(result), "distinct requests", len(result["renders"]),
          "largest prompt", max(v["tokens"] for v in result["renders"].values()))


if __name__ == "__main__":
    main()
