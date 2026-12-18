"""Derive worked-result actions from checked observations, without a reviewer vote."""


def application_findings(assignments, evidence):
    """Reduce semantically assessed records; this function does not prove natural-language entailment."""
    if set(assignments) != set(evidence):
        raise ValueError("required worked-result coverage differs from assigned locations")

    findings = []
    for loc, proof in evidence.items():
        support, rival, basis = proof["support"], proof["rival"], proof["basis"]
        if (support not in {"established", "unresolved", "none"}
                or rival not in {"changes_result", "excluded", "disputed", "none"}
                or not isinstance(basis, str) or not basis.strip()):
            raise ValueError("invalid checked application relationship")
        # A source rule or a supported illustrative case can coexist with a
        # rival that defeats a stronger, unconditional prediction.
        if rival == "changes_result":
            findings.append({"kind": "material_correction", "location": loc, "reason": basis})
        elif rival == "disputed" or support == "unresolved":
            findings.append({"kind": "withhold", "location": loc, "reason": basis})
        elif support != "established":
            # Rejecting one rival never establishes the original prediction.
            findings.append({"kind": "withhold", "location": loc,
                             "reason": "No checked basis establishes this worked result."})
    return findings
