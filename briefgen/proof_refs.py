"""Keep claim context separate from premises with independent provenance."""
from .evidence_refs import quote_key


_ROOT_ROLES = {"stipulated_assumption", "source_unit"}
_DERIVED_ROLES = {"verified_fact", "verified_intermediate"}


def validate_dependencies(target_id, nodes, referenced):
    """Check explicit dependencies, not the semantic validity of an inference."""
    target = quote_key(nodes[target_id]["text"])
    active = {target_id}
    verified = set()

    def visit(key):
        if key in active:
            raise ValueError(f"circular support through {key}")
        if key in verified:
            return
        if key not in nodes:
            raise ValueError(f"unknown premise: {key}")
        node = nodes[key]
        role = node["role"]
        if role != "source_unit" and target and f" {target} " in f" {quote_key(node['text'])} ":
            raise ValueError(f"{key}: restates the target and is not independent support")
        parents = node.get("depends_on", ())
        if role in _ROOT_ROLES:
            if parents:
                raise ValueError(f"{key}: a root premise cannot depend on another claim")
        elif role in _DERIVED_ROLES:
            if not parents:
                raise ValueError(f"{key}: a verified conclusion must retain its dependencies")
            active.add(key)
            for parent in parents:
                visit(parent)
            active.remove(key)
        else:
            raise ValueError(f"{key}: {role} is not independent support")
        verified.add(key)

    for key in referenced:
        visit(key)
