"""
Column-name-agnostic answer checking.

The engine may name or order its columns however it likes, so a gold answer
is a set of values per row (a player name, a yardage, a season) and the check
is whether each value appears somewhere in the matching engine row.
"""
import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Optional, Sequence

_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


@dataclass(frozen=True)
class Verdict:
    passed: bool
    reason: str = ""


def normalize_text(value: str) -> str:
    """Lowercase, strip accents/punctuation/suffixes: 'T.J. Watt' == 'tj watt', 'Beckham Jr.' == 'beckham'."""
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[.'’]", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()

    return " ".join(t for t in text.split() if t not in _SUFFIXES)


def _as_number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None

    if isinstance(value, (int, float)):
        return None if math.isnan(value) else float(value)

    if isinstance(value, str):
        try:
            return float(value.replace(",", "").rstrip("%"))
        except ValueError:
            return None

    return None


def values_match(gold: Any, cell: Any, tolerance: float) -> bool:
    """Numbers match within tolerance (absolute, or relative for large values); text matches after normalizing."""
    gold_num = _as_number(gold)
    if gold_num is not None and not isinstance(gold, str):
        cell_num = _as_number(cell)
        if cell_num is None:
            return False

        allowed = max(tolerance, abs(gold_num) * 0.002)
        return abs(gold_num - cell_num) <= allowed

    if gold is None or cell is None:
        return False

    return normalize_text(str(gold)) == normalize_text(str(cell))


def row_contains(gold_values: Sequence[Any], engine_row: dict, tolerance: float) -> bool:
    cells = list(engine_row.values())

    return all(any(values_match(g, c, tolerance) for c in cells) for g in gold_values)


def check(match: str, gold_rows: list[tuple], engine_rows: list[dict], tolerance: float) -> Verdict:
    """Apply a case's match rule. gold_rows hold only the case's key values, already cut to `rows`."""
    if not gold_rows:
        return Verdict(False, "gold query returned no rows")

    if match == "top":
        if len(engine_rows) < len(gold_rows):
            return Verdict(False, f"engine returned {len(engine_rows)} rows, need at least {len(gold_rows)}")

        for i, gold in enumerate(gold_rows):
            if not row_contains(gold, engine_rows[i], tolerance):
                return Verdict(False, f"row {i + 1}: expected {list(gold)}, got {list(engine_rows[i].values())}")

        return Verdict(True)

    if match == "set":
        for gold in gold_rows:
            if not any(row_contains(gold, row, tolerance) for row in engine_rows):
                return Verdict(False, f"missing {list(gold)}")

        return Verdict(True)

    raise ValueError(f"Unknown match rule {match!r}")
