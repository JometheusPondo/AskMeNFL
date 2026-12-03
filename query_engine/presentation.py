"""
Turns raw result rows into what the frontend renders: typed columns, a
chart spec, a one-sentence answer, and JSON-safe cells.

The model may suggest labels, types and a chart; every suggestion is
checked against the actual result and replaced by deterministic rules when
it does not fit.
"""
import datetime as dt
import decimal
import math
import re
from typing import Any, Optional

from query_engine.contract import ChartSpec, Column
from query_engine.plan import ChartHint, ColumnHint

_COLUMN_TYPES = {"text", "int", "float", "pct", "season", "week", "date", "player", "team"}
_CHART_KINDS = {"bar", "line", "scatter", "none"}

_PLAYER_NAME_KEYS = {"player", "player_name", "player_display_name", "display_name", "name", "passer", "rusher", "receiver"}
_PLAYER_ID_KEYS = re.compile(r"^(player_id|gsis_id|.*_player_id|passer_id|rusher_id|receiver_id)$")
_TEAM_KEYS = {"team", "posteam", "defteam", "opponent_team", "opp", "home_team", "away_team", "team_abbr", "recent_team"}
_PCT_KEYS = re.compile(r"(_pct|_percentage|^pct_|_rate_pct)$|^(pct|completion_pct|catch_pct)$")
_UNITS = (
    (re.compile(r"yards|yds|_yd"), "yds"),
    (re.compile(r"_pct$|percentage|^pct"), "%"),
)

_ACRONYMS = {"td": "TD", "tds": "TDs", "epa": "EPA", "cpoe": "CPOE", "ppr": "PPR", "qb": "QB", "id": "ID", "fg": "FG", "pat": "PAT", "ypc": "YPC", "ypa": "YPA", "int": "INT", "ints": "INTs", "pct": "%"}


def to_cell(value: Any) -> Any:
    """Convert database values to JSON-safe scalars."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return None if math.isnan(value) or math.isinf(value) else value
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value)

    return str(value)


def label_for(key: str) -> str:
    words = key.replace("_", " ").split()
    return " ".join(_ACRONYMS.get(w.lower(), w.capitalize()) for w in words)


def _infer_type(key: str, values: list[Any]) -> str:
    k = key.lower()
    present = [v for v in values if v is not None]

    if k == "season":
        return "season"
    if k == "week":
        return "week"
    if k in _PLAYER_NAME_KEYS or k.endswith("_player_name"):
        return "player"
    if k in _TEAM_KEYS:
        return "team"
    if "date" in k or k == "gameday":
        return "date"
    if present and all(isinstance(v, bool) for v in present):
        return "text"
    if _PCT_KEYS.search(k) and present and all(isinstance(v, (int, float)) for v in present):
        return "pct"
    if present and all(isinstance(v, int) and not isinstance(v, bool) for v in present):
        return "int"
    if present and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in present):
        return "int" if all(float(v).is_integer() for v in present) and not re.search(r"epa|avg|per|rate", k) else "float"

    return "text"


def _decimals(values: list[Any]) -> int:
    floats = [v for v in values if isinstance(v, float) and not v.is_integer()]
    if not floats:
        return 0

    biggest = max(abs(v) for v in floats)
    return 3 if biggest < 1 else 2 if biggest < 10 else 1


def build_columns(keys: list[str], rows: list[dict[str, Any]], hints: dict[str, ColumnHint]) -> tuple[list[Column], list[dict[str, Any]]]:
    """Type every column; scale 0-1 fractions marked as pct to 0-100 so 'pct' always means 0-100."""
    columns: list[Column] = []

    for key in keys:
        values = [r[key] for r in rows]
        hint = hints.get(key) or ColumnHint()
        inferred = _infer_type(key, values)
        col_type = hint.type if hint.type in _COLUMN_TYPES else inferred

        numeric = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if col_type in {"int", "float", "pct"} and len(numeric) != len([v for v in values if v is not None]):
            col_type = inferred

        if col_type == "pct" and numeric and max(abs(v) for v in numeric) <= 1.0 and any(v != 0 for v in numeric):
            for r in rows:
                if isinstance(r[key], (int, float)):
                    r[key] = round(r[key] * 100, 2)

        unit = hint.unit
        if unit is None:
            unit = next((u for pattern, u in _UNITS if pattern.search(key.lower())), None)
            if col_type == "pct":
                unit = "%"

        decimals = hint.decimals
        if decimals is None and col_type in {"float", "pct"}:
            decimals = max(1, _decimals([r[key] for r in rows]))

        columns.append(Column(key=key, label=hint.label or label_for(key), type=col_type, unit=unit, decimals=decimals))

    return columns, rows


def _is_numeric(col: Column) -> bool:
    return col.type in {"int", "float", "pct"}


def _valid_hint(hint: Optional[ChartHint], columns: list[Column], row_count: int) -> Optional[ChartSpec]:
    if hint is None or hint.kind not in _CHART_KINDS:
        return None
    if hint.kind == "none" or row_count < 2:
        return ChartSpec(kind="none", x="", y="")

    by_key = {c.key: c for c in columns}
    ys = [hint.y] if isinstance(hint.y, str) else (hint.y or [])
    if not hint.x or hint.x not in by_key or not ys or any(y not in by_key or not _is_numeric(by_key[y]) for y in ys):
        return None
    if hint.series and hint.series not in by_key:
        return None

    return ChartSpec(kind=hint.kind, x=hint.x, y=hint.y, series=hint.series, title=hint.title, subtitle=hint.subtitle, invertY=hint.invertY)


def _rule_chart(columns: list[Column], rows: list[dict[str, Any]]) -> ChartSpec:
    """Pick a chart from the result's shape when the model gave none or an unusable one."""
    none = ChartSpec(kind="none", x="", y="")
    if len(rows) < 2:
        return none

    numeric = [c for c in columns if _is_numeric(c) and c.type not in {"season", "week"}]
    if not numeric:
        return none

    time = next((c for c in columns if c.type in {"season", "week"}), None)
    label = next((c for c in columns if c.type in {"player", "team"}), None) or next((c for c in columns if c.type == "text"), None)

    if time is not None:
        distinct_time = {r[time.key] for r in rows}
        if len(distinct_time) >= 3:
            distinct_labels = {r[label.key] for r in rows} if label else set()
            series = label.key if label and len(distinct_labels) > 1 else None
            return ChartSpec(kind="line", x=time.key, y=numeric[0].key, series=series)

    if label is not None and len(rows) <= 25:
        return ChartSpec(kind="bar", x=label.key, y=numeric[0].key)

    return none


def choose_chart(hint: Optional[ChartHint], columns: list[Column], rows: list[dict[str, Any]]) -> ChartSpec:
    return _valid_hint(hint, columns, len(rows)) or _rule_chart(columns, rows)


def _format_value(value: Any, column: Optional[Column]) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return str(value) if column and column.type in {"season", "week"} else f"{value:,}"
    if isinstance(value, float):
        if value.is_integer() and not (column and column.type in {"float", "pct"}):
            return f"{int(value):,}"
        decimals = column.decimals if column and column.decimals is not None else 1
        return f"{value:,.{decimals}f}"

    return str(value)


def fill_answer(template: Optional[str], columns: list[Column], rows: list[dict[str, Any]]) -> Optional[str]:
    """Fill {column_key} placeholders from the first row; drop the sentence if any placeholder is unknown."""
    if not template or not rows:
        return None

    by_key = {c.key: c for c in columns}
    first = rows[0]
    keys = re.findall(r"\{([^{}]+)\}", template)
    if any(k not in first for k in keys):
        return None

    return re.sub(r"\{([^{}]+)\}", lambda m: _format_value(first[m.group(1)], by_key.get(m.group(1))), template)
