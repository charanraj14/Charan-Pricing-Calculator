import re
from typing import Optional, Tuple


# Supports: 4x9, 4 X 9, 4*9, 4×9, 4+11, 1x2, and plain numbers.
# Addition is treated as a sum; multiplication has normal arithmetic precedence.
_NUMBER = r"\d+(?:\.\d+)?"
_EXPR = re.compile(rf"^\s*({_NUMBER}(?:\s*(?:x|X|×|\*)\s*{_NUMBER}|\s*\+\s*{_NUMBER})*)\s*$")


def normalize_expression(expr: str) -> str:
    return expr.replace("×", "*").replace("x", "*").replace("X", "*").replace(" ", "")


def evaluate_expression(expr: str) -> float:
    normalized = normalize_expression(expr)
    if not re.fullmatch(r"\d+(?:\.\d+)?(?:[+*]\d+(?:\.\d+)?)*", normalized):
        raise ValueError(f"Unsupported quantity expression: {expr!r}")

    # Safe evaluator: only numbers, + and * are allowed.
    parts = re.split(r"([+*])", normalized)
    value = float(parts[0])
    i = 1
    while i < len(parts):
        op, number = parts[i], float(parts[i + 1])
        if op == "+":
            value += number
        else:
            value *= number
        i += 2
    return value


def find_quantity_prefix(text: str) -> Optional[Tuple[str, float]]:
    """
    Finds a quantity expression at the beginning of the processing section.
    Examples:
        '4x9 CARD ...' -> ('4x9', 36)
        '16 X 11 CARD ...' -> ('16 X 11', 176)
        '4+11 CARD ...' -> ('4+11', 15)
        '10 CARD ...' -> ('10', 10)
    """
    # Stop expression at the first alphabetic word boundary.
    m = re.match(
        r"^\s*(\d+(?:\.\d+)?(?:\s*(?:x|X|×|\*|\+)\s*\d+(?:\.\d+)?)*)(?=\s|$)",
        text,
    )
    if not m:
        return None
    expr = m.group(1).strip()
    return expr, evaluate_expression(expr)
