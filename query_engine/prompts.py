"""
Prompt text for planning and repairing queries.

The system prompt holds everything that is the same for every question
(rules, conventions, schema) so providers can cache it. The user message
holds the question, the facts the engine resolved, similar examples, and
any earlier turns.
"""
import json
import re
from pathlib import Path
from typing import Any, Optional

import yaml

from query_engine.analysis import Analysis
from query_engine.contract import PriorTurn

_EXAMPLES_PATH = Path(__file__).with_name("examples.yaml")

PLAN_FORMAT = """Reply with one JSON object and nothing else:
{
  "status": "answer" | "clarify" | "decline",
  "message": "for clarify/decline: one plain sentence to the user",
  "options": ["for clarify: up to 4 complete rephrased questions the user can pick"],
  "sql": "one DuckDB SELECT statement",
  "assumptions": ["short notes on how you read the question, e.g. 'Regular season only', 'Minimum 200 attempts'"],
  "answer_template": "one sentence answering the question, with {column_key} placeholders filled from the FIRST result row, or null",
  "columns": {"column_key": {"label": "short header", "type": "text|int|float|pct|season|week|date|player|team", "unit": "yds", "decimals": 1}},
  "chart": {"kind": "bar|line|scatter|none", "x": "column_key", "y": "column_key or [keys]", "series": "column_key or null", "title": "short title", "invertY": false} or null,
  "suggestions": ["up to 3 natural follow-up questions"]
}"""

RULES = """You turn questions about NFL statistics into one DuckDB SQL query over the views described below.

Rules:
1. Use only the views and columns listed. Never invent columns. Query views by their bare names.
2. Write a single SELECT (CTEs allowed). No DDL, DML, PRAGMA, file or URL access.
3. Facts the engine resolved (player ids, teams, seasons) are authoritative. Filter players by player_id, never by name text.
4. If the facts list no season and the question implies one season, use the current season. If the question asks about seasons outside the loaded range, decline and say which seasons are loaded.
5. Default to season_type = 'REG' unless the question is about playoffs. State this in assumptions.
6. Prefer player_season / player_game / team_season / team_game for box-score totals. Use plays only for situations (down, field position, quarter, score, pass depth, etc.).
7. Rate stats (completion %, yards per attempt, catch rate) must be computed from summed components, never averaged across games or summed. Express percentages on a 0-100 scale rounded to 1 decimal and mark them type "pct".
8. For leaderboards and rate stats, apply a sensible minimum (e.g. 200 pass attempts, 100 carries, 50 targets for a full season) unless the question gives one, and say so in assumptions.
9. Return the columns a fan needs to read the answer: a readable name (player_display_name or players.display_name, team abbreviation), the season/week/opponent when relevant, the asked stat first, then 1-3 supporting stats. Include player_id when rows are players.
10. Order results so the answer is the first row. LIMIT leaderboards to 10 unless asked otherwise; never return more than 500 rows.
11. When a question is ambiguous in a way that changes the answer (two players with the name, unclear stat), return status "clarify" with options. When it cannot be answered from this data (predictions, opinions, data not in the schema), return status "decline".
12. For follow-up questions, reuse the previous turn's SQL and change only what the user asked to change.
13. answer_template must only reference column keys your SQL returns.

Chart guidance: bar for ranked lists of players/teams; line when x is season or week; scatter only when comparing two numeric stats across many rows; null for single-row answers. invertY true only when lower values are better."""


def system_prompt(schema_text: str, conventions_text: str) -> str:
    return f"{RULES}\n\nConventions:\n{conventions_text}\n\nSchema:\n{schema_text}\n\n{PLAN_FORMAT}"


def facts_text(analysis: Analysis, current_season: int) -> str:
    lines: list[str] = [f"Current season: {current_season}."]

    for ref in analysis.players:
        p = ref.player
        lines.append(f"Player: \"{ref.mention}\" = {p.display_name}, player_id '{p.player_id}' ({p.position or '?'}, {p.team or '?'}).")

    for amb in analysis.ambiguous:
        options = "; ".join(f"{c.display_name} '{c.player_id}' ({c.position}, {c.team})" for c in amb.candidates)
        lines.append(f"Ambiguous player name \"{amb.mention}\": could be {options}.")

    for team in analysis.teams:
        lines.append(f"Team: \"{team.matched}\" = {team.name}, team abbreviation '{team.abbr}'.")

    if analysis.seasons:
        s = analysis.seasons
        lines.append(f"Seasons: {s.label} (from \"{s.source}\").")
    else:
        lines.append("Seasons: none stated.")

    lines.append("Season type: postseason." if analysis.postseason else "Season type: regular season unless the question says otherwise.")
    if analysis.weeks:
        lines.append(f"Weeks: {', '.join(map(str, analysis.weeks))}.")

    return "\n".join(lines)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def load_examples() -> list[dict[str, Any]]:
    with open(_EXAMPLES_PATH) as handle:
        return yaml.safe_load(handle)["examples"]


def pick_examples(question: str, examples: list[dict[str, Any]], k: int = 4) -> list[dict[str, Any]]:
    """The k examples sharing the most words with the question (Jaccard overlap)."""
    q = _words(question)

    def overlap(example: dict[str, Any]) -> float:
        e = _words(example["question"])
        return len(q & e) / (len(q | e) or 1)

    return sorted(examples, key=overlap, reverse=True)[:k]


def _render_example(example: dict[str, Any]) -> str:
    plan = {
        "status": "answer",
        "sql": example["sql"].strip(),
        "assumptions": example.get("assumptions", []),
        "answer_template": example.get("answer_template"),
        "columns": example.get("columns", {}),
        "chart": example.get("chart"),
        "suggestions": [],
    }
    return f"Question: {example['question']}\nFacts:\n{example['facts']}\nReply:\n{json.dumps(plan, indent=1)}"


def user_prompt(question: str, facts: str, examples: list[dict[str, Any]], context: list[PriorTurn]) -> str:
    parts = ["Examples:\n\n" + "\n\n".join(_render_example(e) for e in examples)]

    if context:
        turns = "\n".join(f"- Q: {t.question}\n  SQL: {t.sql or '(none)'}" for t in context)
        parts.append(f"Earlier turns in this conversation, oldest first:\n{turns}")

    parts.append(f"Question: {question}\nFacts:\n{facts}\nReply:")
    return "\n\n".join(parts)


def repair_prompt(original_user_prompt: str, sql: Optional[str], problem: str) -> str:
    return (
        f"{original_user_prompt}\n\nYour previous reply used this SQL:\n{sql or '(none)'}\n\n"
        f"It failed: {problem}\nFix the problem and reply with the full JSON object again."
    )
