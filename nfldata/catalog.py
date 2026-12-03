"""Load schema.yaml and expand it into the full per-view column description the question engine reads.

Output shape (dict, YAML or JSON):
  {version, coverage: {seasons, current_season, latest_completed_week}, conventions: [str], joins: [str],
   views: {name: {description, grain, primary_key, notes, columns: {col: {type, description}}}}}
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

import duckdb
import yaml

if TYPE_CHECKING:
    from nfldata.store import NflStore

SCHEMA_PATH = Path(__file__).parent / "schema.yaml"


class CatalogError(Exception):
    pass


LIVE_COLUMNS_SQL = """
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'main'
    ORDER BY table_name, ordinal_position
"""

COVERAGE_SQL = """
    SELECT list(DISTINCT season ORDER BY season),
           max(season),
           max(week) FILTER (WHERE season = (SELECT max(season) FROM games) AND is_played)
    FROM games
"""


def _fetch(source: "NflStore | duckdb.DuckDBPyConnection", sql: str) -> list[tuple]:
    if isinstance(source, duckdb.DuckDBPyConnection):
        return source.execute(sql).fetchall()
    return source.query(sql, max_rows=100_000).rows


def _live_columns(source: "NflStore | duckdb.DuckDBPyConnection") -> dict[str, list[tuple[str, str]]]:
    """Column names and DuckDB types for every view and table in the main schema, in order."""
    columns: dict[str, list[tuple[str, str]]] = {}
    for table, column, data_type in _fetch(source, LIVE_COLUMNS_SQL):
        columns.setdefault(table, []).append((column, data_type))
    return columns


def _described_columns(spec: dict, groups: dict[str, dict[str, str]]) -> dict[str, str]:
    """A view's own column descriptions win over the shared group descriptions."""
    described: dict[str, str] = {}

    for group in spec.get("column_groups", []):
        described.update(groups[group])
    described.update(spec.get("columns", {}))
    return described


def load_catalog(source: Optional["NflStore | duckdb.DuckDBPyConnection"] = None) -> dict[str, Any]:
    """Expand schema.yaml. Given a store or connection, columns follow the live view order and carry
    types, a `coverage` block reports loaded seasons, and any undescribed column raises CatalogError."""
    spec_file = yaml.safe_load(SCHEMA_PATH.read_text())
    groups = spec_file.get("column_groups", {})
    live = _live_columns(source) if source is not None else None

    views: dict[str, Any] = {}
    undescribed: list[str] = []

    for name, spec in spec_file["views"].items():
        described = _described_columns(spec, groups)

        if live is None:
            columns = {col: {"type": None, "description": text} for col, text in described.items()}
        else:
            if name not in live:
                raise CatalogError(f"View {name} is described but does not exist in the database")

            live_names = {col for col, _ in live[name]}
            stale = [col for col in spec.get("columns", {}) if col not in live_names]
            if stale:
                raise CatalogError(f"View {name} describes columns it does not have: {', '.join(stale)}")

            columns = {}
            for col, data_type in live[name]:
                if col not in described:
                    undescribed.append(f"{name}.{col}")
                columns[col] = {"type": data_type, "description": described.get(col)}

        views[name] = {
            "description": spec["description"],
            "grain": spec["grain"],
            "primary_key": spec.get("primary_key"),
            "notes": spec.get("notes"),
            "columns": columns,
        }

    if undescribed:
        raise CatalogError(f"Columns missing from schema.yaml: {', '.join(undescribed)}")

    coverage = None
    if source is not None:
        seasons, current_season, latest_week = _fetch(source, COVERAGE_SQL)[0]
        coverage = {"seasons": seasons, "current_season": current_season,
                    "latest_completed_week": latest_week}

    return {
        "version": spec_file["version"],
        "coverage": coverage,
        "conventions": spec_file["conventions"],
        "joins": spec_file["joins"],
        "views": views,
    }


def dump(catalog: dict[str, Any], fmt: str = "yaml") -> str:
    if fmt == "json":
        return json.dumps(catalog, indent=2)
    return yaml.safe_dump(catalog, sort_keys=False, width=120, allow_unicode=True)


def queryable_views() -> list[str]:
    """Names the question engine may reference. Everything else (raw.*, meta.*) is off limits."""
    return list(yaml.safe_load(SCHEMA_PATH.read_text())["views"])
