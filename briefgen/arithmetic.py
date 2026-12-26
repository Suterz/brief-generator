"""Check narrator arithmetic independently of the local model's prose."""
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import combinations, product
import operator
import re


OPERATIONS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
ROUNDED_DECIMAL = r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,2})?"


class UndefinedArithmetic(ValueError):
    """An undefined expression is repairable, or a point to skip in a finite search."""


def _parse(expression, allow_powers):
    if not isinstance(expression, str) or len(expression) > 120:
        raise ValueError("arithmetic expression must be short text")
    if "#" in expression:
        raise ValueError("invalid arithmetic expression")
    if allow_powers:
        expression = expression.replace("^", "**").replace("×", " * ").replace("÷", " / ")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as error:
        raise ValueError("invalid arithmetic expression") from error
    if sum(1 for _ in ast.walk(tree)) > 40:
        raise ValueError("arithmetic expression is too complex")
    return expression, tree.body


def calculate(expression, *, allow_powers=False, bindings=None):
    """Interpret bounded numeric notation without evaluating arbitrary code."""
    expression, root = _parse(expression, allow_powers)

    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(expression, node)
            # Bound the power of ten before Fraction constructs the numerator or denominator.
            scale = re.search(r"[eE][+-]?(\d+)$", literal.replace("_", ""))
            if scale and int(scale[1]) > len(literal) + 12:
                raise ValueError("arithmetic literal exceeds the exact numeric size limit")
            exact = Fraction(literal)
        elif isinstance(node, ast.Name) and bindings is not None and node.id in bindings:
            raw = bindings[node.id]
            if type(raw) not in (int, str, Fraction) or len(str(raw)) > 40:
                raise ValueError("bindings must be bounded exact values")
            if isinstance(raw, str) and not re.fullmatch(r"[+-]?\d{1,12}(?:[./]\d{1,12})?", raw):
                raise ValueError("use an integer, decimal or fraction as a variable binding")
            exact = Fraction(raw)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            exact = value(node.operand)
            if isinstance(node.op, ast.USub):
                exact = -exact
        elif isinstance(node, ast.BinOp) and type(node.op) in OPERATIONS:
            exact = OPERATIONS[type(node.op)](value(node.left), value(node.right))
        elif allow_powers and isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            base, exponent = value(node.left), value(node.right)
            if exponent.denominator != 1 or abs(exponent) > 12:
                raise ValueError("arithmetic requires a bounded integer exponent")
            exact = base ** int(exponent)
        else:
            raise ValueError("only arithmetic with numbers is supported")
        if max(abs(exact.numerator), exact.denominator) > 10**12:
            raise ValueError("arithmetic numerator or denominator exceeds the exact numeric size limit")
        return exact

    try:
        return value(root)
    except ZeroDivisionError as error:
        raise UndefinedArithmetic("arithmetic cannot divide by zero") from error


COMPARISONS = {"=": operator.eq, "!=": operator.ne, "<": operator.lt,
               "<=": operator.le, ">": operator.gt, ">=": operator.ge}


def _holds(comparison, bindings):
    left = calculate(comparison["left"], allow_powers=True, bindings=bindings)
    right = calculate(comparison["right"], allow_powers=True, bindings=bindings)
    if comparison["operator"] not in COMPARISONS:
        raise ValueError("unsupported comparison operator")
    return COMPARISONS[comparison["operator"]](left, right)


def check_counterexample(claim, bindings, assumptions):
    """Check a numerical witness under stated comparisons, not a universal claim."""
    if not all(_holds(assumption, bindings) for assumption in assumptions):
        return "outside_assumptions"
    return "satisfies_claim" if _holds(claim, bindings) else "verified_counterexample"


def check_invariance_pair(source, predictor, first, second, *, assumptions=(), fixed=()):
    """Look for a changed result while the claimed predictor is held constant.

    This checks the given formalization and points. It does not establish
    that the expressions or assumptions correctly represent source prose.
    """
    assumptions = tuple(assumptions)
    if not all(_holds(condition, values) for values in (first, second) for condition in assumptions):
        return "outside_assumptions"
    if any(calculate(name, bindings=first) != calculate(name, bindings=second) for name in fixed):
        return "changed_fixed_input"
    outcomes = [calculate(source, allow_powers=True, bindings=values) for values in (first, second)]
    if (calculate(predictor, allow_powers=True, bindings=first)
            != calculate(predictor, allow_powers=True, bindings=second)):
        return "predictor_changed"
    if outcomes[0] != outcomes[1]:
        return "verified_counterexample"
    return "same_outcome"


def search_dependency(source, predictor, relation, *, fixed=(), assumptions=()):
    """Find a counterexample to a proposed formalization on a finite positive grid."""
    if relation not in {"determined_by", "strictly_increases", "strictly_decreases"}:
        raise ValueError("unsupported dependency relation")
    fixed, assumptions = tuple(fixed), tuple(assumptions)
    keys = set(fixed)
    if not all(key.isidentifier() for key in keys):
        raise ValueError("invalid fixed variable name")
    for expression in (source, predictor, *(condition[side] for condition in assumptions
                                           for side in ("left", "right"))):
        if len(expression) > 120:
            raise ValueError("expression exceeds the arithmetic size limit")
        try:
            tree = ast.parse(expression.replace("^", "**"), mode="eval")
        except SyntaxError as error:
            raise ValueError("invalid dependency expression") from error
        keys.update(node.id for node in ast.walk(tree) if isinstance(node, ast.Name))
    if len(keys) > 5:
        raise ValueError("finite search supports at most five variables")

    groups = {}
    order = sorted(keys)
    for values in product((1, 2, 3, 4), repeat=len(order)):
        bindings = dict(zip(order, values))
        try:
            if not all(_holds(condition, bindings) for condition in assumptions):
                continue
            x = calculate(predictor, bindings=bindings, allow_powers=True)
            y = calculate(source, bindings=bindings, allow_powers=True)
        except UndefinedArithmetic:
            continue
        groups.setdefault(tuple(bindings[key] for key in fixed), []).append((x, y, bindings))
    for group in groups.values():
        for first, second in combinations(sorted(group, key=lambda row: row[0]), 2):
            x1, y1, a = first
            x2, y2, b = second
            if ((relation == "determined_by" and x1 == x2 and y1 != y2)
                    or (relation == "strictly_increases" and x1 < x2 and y1 >= y2)
                    or (relation == "strictly_decreases" and x1 < x2 and y1 <= y2)):
                return {"first": a, "second": b, "predictor_values": [str(x1), str(x2)],
                        "source_values": [str(y1), str(y2)]}
    return None


def check_rounded_power(expression, reported):
    """Check an explicitly rounded decimal power against its exact rounding interval."""
    source, power = _parse(expression.strip(), True)
    if not isinstance(power, ast.BinOp) or not isinstance(power.op, ast.Pow):
        raise ValueError("round only a single power; enclose a compound exponent in parentheses")
    base_text = ast.get_source_segment(source, power.left)
    text = reported.strip().removeprefix("≈").strip()
    if (not re.fullmatch(r"\d+(?:\.\d+)?", base_text) or len(text) > 24
            or not re.fullmatch(ROUNDED_DECIMAL, text)):
        raise ValueError("use a positive numeric base and an explicitly rounded decimal result")
    base = calculate(base_text)
    exponent = calculate(ast.get_source_segment(source, power.right))
    if not 0 < base <= 10**6 or abs(exponent) > 12 or exponent.denominator > 100:
        raise ValueError("rounded power exceeds the bounded base or exponent range")
    decimal = Decimal(text)
    places = decimal.as_tuple().exponent
    if abs(places) > 18:
        raise ValueError("rounded power exceeds the supported decimal precision")
    half_unit = Fraction(10) ** places / 2
    rounded = Fraction(decimal)
    # Raising both sides to the positive denominator preserves order.
    exact = base ** exponent.numerator
    lower = max(0, rounded - half_unit) ** exponent.denominator
    upper = (rounded + half_unit) ** exponent.denominator
    if not lower <= exact <= upper:
        with localcontext() as ctx:
            ctx.prec = 50
            estimate = (Decimal(base.numerator) / base.denominator) ** (
                Decimal(exponent.numerator) / exponent.denominator)
        raise ValueError(f"reported rounding does not agree with the power; value is about {estimate:.12g}")


def checked_comparisons(entries):
    findings = []
    if not isinstance(entries, list) or len(entries) > 8:
        raise ValueError("too many arithmetic comparisons")
    for comparison in entries:
        a, b = comparison["a"], comparison["b"]
        left, right = calculate(a["expression"]), calculate(b["expression"])
        relation = "<" if left < right else ">" if left > right else "="
        findings.append({"a": a["name"], "a_value": str(left), "b": b["name"], "b_value": str(right),
                         "relation": relation, "unit": comparison["unit"]})
    return findings
