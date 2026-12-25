"""Staging-only DeepSeek storyteller intake, without rendering."""
from argparse import ArgumentParser
from pathlib import Path

from .contracts import CONCISE_CRITIQUE, check_brief, digest, obj, read, save, verify_snapshots
from .runtime import Calls
from .semantic import SYNTH, prompt_passage, require_legacy_bundle
from .workflow import Stop


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--tandem-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    bundle = read(args.bundle)
    result = {"bundle_sha256": digest(bundle)}
    try:
        require_legacy_bundle(bundle)
        request, brief, evidence = (bundle[key] for key in ("request", "brief", "evidence"))
        verify_snapshots(evidence, args.bundle.parent / "retrieval")
        check_brief(request, evidence, brief, mechanical_only=True)
        if digest(bundle["assignment"]) != evidence["assignment_sha256"]:
            raise ValueError("bundle assignment does not bind its evidence")
        packet = {"request": request, "brief": brief["content"], "sources": evidence["sources"],
                  "passages": [prompt_passage(row) for row in evidence["passages"]]}
        reconsider = args.bundle.parent / "reconsideration.json"
        if reconsider.exists():
            dispute = read(reconsider)
            if dispute["bundle_sha256"] != result["bundle_sha256"]:
                raise ValueError("reconsideration does not bind the exact brief")
            packet["reconsideration"] = dispute
        lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
        with Calls.for_tandem(args.out, args.tandem_root, lease).tandem(args.tandem_root) as call:
            intake = call("story-intake", SYNTH / "story-intake.md", packet,
                          obj(**CONCISE_CRITIQUE["properties"]), 1000)
            result.update(intake, model=call.identity)
        result["status"] = "brief_repair_required" if result["findings"] else "accepted"
    except Stop as error:
        result.update(status=error.status, reason=str(error))
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        result.update(status="infrastructure_error", reason=str(error))
    save(args.out / "intake-outcome.json", result)


if __name__ == "__main__":
    main()
