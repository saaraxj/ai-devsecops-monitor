"""Deterministic display normalization for structured claims, not AI confidence.

Only explicitly labelled compatible units can convert saved measurements. Fact,
field and evidence identity checks remain the caller's responsibility.
"""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from math import isclose, isfinite

from app.analytics.statistics import PROCESS_METRICS, SYSTEM_METRICS

TOKEN = re.compile(
    r"(?<![\w:])[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?"
    r"(?:\s*(?P<unit>GiB/s|MiB/s|KiB/s|GB/s|MB/s|KB/s|B/s|"
    r"bytes/s|GiB|MiB|KiB|GB|MB|KB|bytes|B|%|milliseconds|ms|seconds|s)"
    r"(?![\w/]))?"
)
SCALES = {
    "B": 1,
    "bytes": 1,
    "KB": 1000,
    "MB": 1000**2,
    "GB": 1000**3,
    "KiB": 1024,
    "MiB": 1024**2,
    "GiB": 1024**3,
}
COUNTS = {"count", "sample_count", "paired_samples", "gap_count"}
UNITLESS = {"correlation", "standardized_deviation"}


def tokens(statement):
    result = []
    for match in TOKEN.finditer(statement.replace("−", "-")):
        unit = match["unit"] or ""
        literal = match[0][: -len(unit)].strip() if unit else match[0]
        result.append((literal.replace(",", ""), unit))
    return result


def converted(actual, fact, field, unit):
    if field in COUNTS or field in UNITLESS:
        return actual if not unit else None
    source = (
        fact.get("unit")
        or {**PROCESS_METRICS, **SYSTEM_METRICS}.get(
            fact.get("metric") or fact.get("feature"), ("", "")
        )[0]
    )
    if field in {"duration_seconds", "covered_seconds"}:
        source = "seconds"
    if not unit:
        return actual
    if unit == "%":
        return actual if str(source).startswith("%") else None
    if unit in {"s", "seconds", "ms", "milliseconds"}:
        return (
            actual / (0.001 if unit in {"ms", "milliseconds"} else 1)
            if source in {"seconds", "s"}
            else None
        )
    rate = unit.endswith("/s")
    base = unit[:-2] if rate else unit
    if base in SCALES and source == ("bytes/s" if rate else "bytes"):
        return actual / SCALES[base]
    return None


def display_matches(literal, actual):
    """Match the displayed precision, including rounding ties; never a broad tolerance."""
    if actual is None:
        return False
    try:
        value = Decimal(literal)
        precision = Decimal(1).scaleb(value.as_tuple().exponent)
        expected = Decimal(str(actual)).quantize(precision, rounding=ROUND_HALF_UP)
        return value == expected and isclose(float(value), actual, rel_tol=0.005, abs_tol=1e-9)
    except (InvalidOperation, ValueError):
        return False


def check_matches(check, fact, literals):
    actual = fact.get(check.field)
    if isinstance(actual, bool) or not isinstance(actual, (int, float)) or not isfinite(actual):
        return False
    if not isfinite(check.value):
        return False
    if isclose(actual, check.value, rel_tol=1e-4, abs_tol=1e-4):
        return True
    # Some structured outputs supply the displayed rather than stored-unit value.
    # Require that exact value in the prose with explicit compatible units.
    return any(
        unit
        and isclose(float(literal), check.value, rel_tol=1e-9, abs_tol=1e-9)
        and display_matches(literal, converted(actual, fact, check.field, unit))
        for literal, unit in literals
    )


def prose_matches(literal, unit, check, fact):
    actual = fact.get(check.field)
    if isinstance(actual, bool) or not isinstance(actual, (int, float)) or not isfinite(actual):
        return False
    if unit:
        return display_matches(literal, converted(actual, fact, check.field, unit))
    return isclose(float(literal), actual, rel_tol=0.005, abs_tol=0.005)
