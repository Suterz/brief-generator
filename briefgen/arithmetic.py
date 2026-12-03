"""Check narrator arithmetic independently of the local model's prose."""
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import operator
import re


OPERATIONS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def calculate(expression, *, allow_powers=False):
    """Interpret bounded numeric notation without evaluating arbitrary code."""
    if not isinstance(expression, str) or len(expression) > 120:
        raise ValueError("arithmetic expression must be short text")
    if allow_powers:
        expression = expression.replace("^", "**")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as error:
        raise ValueError("invalid arithmetic expression") from error
    if sum(1 for _ in ast.walk(tree)) > 40:
        raise ValueError("arithmetic expression is too complex")

    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            exact = Fraction(ast.get_source_segment(expression, node))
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

    return value(tree.body)


def check_rounded_power(expression, reported):
    """Check an explicitly rounded decimal power against its exact rounding interval."""
    power = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:\^|\*\*)\s*(.+?)\s*", expression)
    text = reported.strip().removeprefix("≈").strip()
    if not power or len(text) > 24 or not re.fullmatch(r"\d+(?:\.\d+)?(?:[eE][+-]?\d{1,2})?", text):
        raise ValueError("use a positive numeric base and an explicitly rounded decimal result")
    base = calculate(power[1])
    exponent = calculate(power[2].replace("×", "*"))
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
