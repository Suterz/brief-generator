"""Send development-control packets through the ordinary bundle reviewer."""
from argparse import ArgumentParser
from pathlib import Path

from briefgen.contracts import read, save
from briefgen.reviewer_v8 import review_bundle
from briefgen.runtime import Calls


def control_bundle(packet):
    target = packet["target_claim"]
    references = packet["authorized_evidence_ids"]
    request = {"question": "Does the stated conclusion follow from the cited record?",
               "audience": "general"}
    evidence = {"sources": [], "passages": packet["evidence"], "material": []}
    content = {
        "facts": [{"id": "f1", "proposition": target, "evidence_ids": references}],
        "introduction": {"explanation": "Does the cited record establish the conclusion?", "fact_ids": ["f1"]},
        "steps": [{"explanation": text, "fact_ids": ["f1"]}
                  for text in packet.get("unverified_context_only", ())],
        "conclusion": {"explanation": target, "fact_ids": ["f1"]},
    }
    return request, evidence, {"content": content}


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("root", "out", "cases"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--profile", choices=("scoped", "v8"), default="scoped")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    summary = {}
    with Calls.for_tandem(args.out, args.root, lease).tandem(args.root) as call:
        for key, packet in sorted(read(args.cases).items()):
            request, evidence, brief = control_bundle(packet)
            receipt = review_bundle(args.out, call, request, {}, evidence, brief, key,
                                    profile=args.profile)
            summary[key] = receipt["decision"]
            save(args.out / "summary.json", summary)
            print(key, receipt["decision"], flush=True)


if __name__ == "__main__":
    main()
