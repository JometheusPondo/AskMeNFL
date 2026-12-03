"""Player name aliases and name-to-gsis_id resolution.

Play-by-play abbreviates names ("J.Allen", "Jos.Allen") and different players share names,
so every lookup should end at a gsis_id. build_aliases() runs at ingest time;
resolve_player() runs at question time.
"""

import csv
import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Optional

import duckdb
import polars as pl

if TYPE_CHECKING:
    from nfldata.store import NflStore

MANUAL_ALIASES = Path(__file__).parent / "aliases_manual.csv"

SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}

# How much a match on each alias kind is worth before activity is considered.
# "alt" is any other full name: a legal first name, an earlier name (Josh Hines-Allen was Josh Allen).
ALIAS_WEIGHTS = {"manual": 1.0, "full": 1.0, "abbrev": 0.85, "alt": 0.7, "last": 0.55}

FUZZY_THRESHOLD = 0.90
CONFIDENCE_MARGIN = 0.25


def normalize_name(name: str | None) -> str:
    """Lowercase, strip accents, punctuation and generational suffixes: "Amon-Ra St. Brown" -> "amon ra st brown"."""
    if not name:
        return ""

    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = text.lower().replace("'", "").replace("’", "")
    text = re.sub(r"[^a-z0-9]+", " ", text)

    tokens = [t for t in text.split() if t not in SUFFIXES]

    # Join runs of initials so "T.J. Watt", "T. J. Watt" and "TJ Watt" all become "tj watt".
    merged: list[str] = []
    joining = False
    for token in tokens:
        if len(token) == 1 and joining:
            merged[-1] += token
        else:
            merged.append(token)
            joining = len(token) == 1
    return " ".join(merged)


def _alias_rows(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, str]]:
    """Collect (player_id, alias, alias_type) from every source that spells player names."""
    rows: list[tuple[str, str, str]] = []

    players = con.execute("""
        SELECT gsis_id, display_name, first_name, last_name, football_name, common_first_name, short_name
        FROM raw.players WHERE gsis_id IS NOT NULL
    """).fetchall()

    for pid, display, first, last, football, common_first, short in players:
        rows.append((pid, display, "full"))
        for given in {first, football, common_first}:
            if given and last:
                rows.append((pid, f"{given} {last}", "full"))
        rows.append((pid, short, "abbrev"))
        rows.append((pid, last, "last"))

    abbreviated = con.execute("""
        SELECT DISTINCT player_id, player_name FROM raw.player_stats_week
        UNION SELECT DISTINCT passer_player_id, passer_player_name FROM raw.pbp
        UNION SELECT DISTINCT rusher_player_id, rusher_player_name FROM raw.pbp
        UNION SELECT DISTINCT receiver_player_id, receiver_player_name FROM raw.pbp
    """).fetchall()
    rows.extend((pid, name, "abbrev") for pid, name in abbreviated)

    rostered = con.execute("""
        SELECT DISTINCT gsis_id, full_name, football_name, last_name FROM raw.rosters_weekly
        WHERE gsis_id IS NOT NULL
    """).fetchall()
    for pid, full, football, last in rostered:
        rows.append((pid, full, "full"))
        if football and last:
            rows.append((pid, f"{football} {last}", "full"))

    with open(MANUAL_ALIASES, newline="") as handle:
        for entry in csv.DictReader(row for row in handle if not row.startswith("#")):
            rows.append((entry["player_id"], entry["alias"], "manual"))

    return [(pid, alias, kind) for pid, alias, kind in rows if pid and alias]


def build_aliases(con: duckdb.DuckDBPyConnection) -> None:
    """Rebuild main.player_aliases: one row per (player, normalized alias), keeping the strongest kind."""
    display = dict(con.execute("SELECT gsis_id, display_name FROM raw.players WHERE gsis_id IS NOT NULL").fetchall())

    records = []
    for pid, alias, kind in _alias_rows(con):
        alias_norm = normalize_name(alias)
        if kind == "full" and alias_norm != normalize_name(display.get(pid)):
            kind = "alt"
        records.append({"player_id": pid, "alias": alias, "alias_norm": alias_norm, "alias_type": kind,
                        "weight": ALIAS_WEIGHTS[kind]})
    df = pl.DataFrame(records).filter(pl.col("alias_norm") != "")

    con.register("alias_rows", df.to_arrow())
    con.execute("""
        CREATE OR REPLACE TABLE player_aliases AS
        SELECT player_id, alias_norm, arg_max(alias, weight) AS alias, arg_max(alias_type, weight) AS alias_type
        FROM alias_rows
        GROUP BY player_id, alias_norm
        ORDER BY alias_norm, player_id
    """)
    con.unregister("alias_rows")


@dataclass(frozen=True)
class PlayerCandidate:
    player_id: str
    display_name: str
    position: Optional[str]
    team: Optional[str]
    games_played: int
    games_in_season: Optional[int]
    last_season: Optional[int]
    matched_alias: str
    alias_type: str
    score: float


@dataclass(frozen=True)
class Resolution:
    query: str
    candidates: list[PlayerCandidate]
    best: Optional[PlayerCandidate]

    @property
    def is_ambiguous(self) -> bool:
        return self.best is None and len(self.candidates) > 1


def _score(alias_type: str, similarity: float, games: int, last_season: Optional[int],
           newest_season: int) -> float:
    """Name match quality first, then how much the player actually played.

    Range 0 to 1.75: name match up to 1.0 (current full name or nickname 1.0, play-by-play
    abbreviation 0.85, other full names 0.7, last name only 0.55, scaled down by fuzzy similarity), plus up to 0.5 for
    games played (full at 40+), plus 0.25 if active in the newest season (0.125 if ever active).
    An exact full-name hit on an active starter scores about 1.75.
    """
    match = ALIAS_WEIGHTS[alias_type] * similarity
    activity = min(math.log1p(games) / math.log1p(40), 1.0)
    recency = 1.0 if last_season == newest_season else 0.5 if last_season else 0.0
    return round(match + 0.5 * activity + 0.25 * recency, 4)


RESOLVE_SQL = """
WITH matches AS (
    SELECT player_id, alias, alias_type,
           CASE WHEN alias_norm = $q THEN 1.0 ELSE jaro_winkler_similarity(alias_norm, $q) END AS similarity
    FROM player_aliases
    WHERE alias_norm = $q OR jaro_winkler_similarity(alias_norm, $q) >= $threshold
),

best_alias AS (
    SELECT player_id, arg_max(alias, similarity) AS alias, arg_max(alias_type, similarity) AS alias_type,
           max(similarity) AS similarity
    FROM matches GROUP BY player_id
)

SELECT b.player_id, p.display_name, p.position, p.position_group, p.team, p.games_played,
       p.last_season_played, b.alias, b.alias_type, b.similarity,
       (SELECT max(season) FROM games) AS newest_season,
       (SELECT count(*) FROM player_game g WHERE g.player_id = b.player_id AND g.season = $season) AS games_in_season,
       EXISTS (SELECT 1 FROM rosters r WHERE r.player_id = b.player_id AND r.season = $season) AS on_roster
FROM best_alias b
JOIN players p USING (player_id)
"""


def resolve_player(store: "NflStore", name: str, season: Optional[int] = None,
                   position: Optional[str] = None, limit: int = 5) -> Resolution:
    """Rank players matching a free-text name. `best` is set only when one candidate clearly wins.

    Exact alias matches always beat fuzzy ones; fuzzy matching only runs as a typo fallback.
    """
    query = normalize_name(name)
    if not query:
        return Resolution(name, [], None)

    # A single word ("Longest", "Allen") must match an alias exactly; fuzzy matching is for typos in full names.
    threshold = FUZZY_THRESHOLD if " " in query else 1.01

    result = store.query(
        RESOLVE_SQL,
        {"q": query, "threshold": threshold, "season": season or -1},
        max_rows=500,
    )

    rows = result.dicts()
    exact = [r for r in rows if r["similarity"] == 1.0]
    rows = exact or rows

    candidates = []
    for row in rows:
        if season is not None and not (row["on_roster"] or row["games_in_season"]):
            continue
        if position and position.upper() not in {row["position"], row["position_group"]}:
            continue

        candidates.append(PlayerCandidate(
            player_id=row["player_id"],
            display_name=row["display_name"],
            position=row["position"],
            team=row["team"],
            games_played=row["games_played"],
            games_in_season=row["games_in_season"] if season is not None else None,
            last_season=row["last_season_played"],
            matched_alias=row["alias"],
            alias_type=row["alias_type"],
            score=_score(row["alias_type"], row["similarity"], row["games_played"],
                         row["last_season_played"], row["newest_season"]),
        ))

    candidates.sort(key=lambda c: (c.score, c.games_played), reverse=True)
    candidates = candidates[:limit]

    best = None
    if len(candidates) == 1 or (candidates and candidates[0].score - candidates[1].score >= CONFIDENCE_MARGIN):
        best = candidates[0]

    return Resolution(name, candidates, best)
