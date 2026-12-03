"""
Renders the data layer's catalog into the schema section of the prompt.

The text is identical for every question so the provider can cache it.
Columns repeated across views with the same meaning (the stat columns shared
by player_game, player_season, team_game and team_season) are described once
and listed by name afterwards.
"""
from typing import Any

# Views the model should not query directly; player_aliases is used by code-side name resolution.
_HIDDEN_VIEWS = {"player_aliases"}


def render_schema(catalog: dict[str, Any], queryable: set[str]) -> str:
    described: dict[str, str] = {}
    lines: list[str] = []

    for name, view in catalog["views"].items():
        if name not in queryable or name in _HIDDEN_VIEWS:
            continue

        lines.append(f"### {name}")
        lines.append(view["description"].strip())
        lines.append(f"Grain: {view['grain']}")
        if view.get("notes"):
            lines.append(f"Notes: {view['notes'].strip()}")

        repeated: list[str] = []
        for col, spec in view["columns"].items():
            desc = (spec.get("description") or "").strip()
            key = f"{col}|{desc}"
            if key in described:
                repeated.append(col)
                continue

            described[key] = name
            lines.append(f"- {col} {spec.get('type', '')}: {desc}")

        if repeated:
            lines.append(f"- Also (same meaning as above): {', '.join(repeated)}")
        lines.append("")

    return "\n".join(lines)


def render_conventions(catalog: dict[str, Any]) -> str:
    coverage = catalog.get("coverage", {})
    seasons = coverage.get("seasons") or []
    lines = [f"- {c.strip()}" for c in catalog.get("conventions", [])]

    if seasons:
        lines.append(f"- Loaded seasons: {min(seasons)}–{max(seasons)}. Current season: {coverage.get('current_season')}, "
                     f"latest completed week: {coverage.get('latest_completed_week')}.")

    lines.extend(f"- Join: {j}" for j in catalog.get("joins", []))
    return "\n".join(lines)
