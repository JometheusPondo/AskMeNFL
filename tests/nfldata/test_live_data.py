"""Checks against the real database. Run `python -m nfldata refresh` first."""

import pytest

from nfldata import catalog
from nfldata.players import resolve_player


def test_every_view_column_is_described(live_store):
    described = catalog.load_catalog(live_store)
    for name, view in described["views"].items():
        missing = [c for c, spec in view["columns"].items() if not spec["description"]]
        assert not missing, f"{name}: {missing}"


def test_coverage_reaches_current_season(live_store):
    coverage = catalog.load_catalog(live_store)["coverage"]
    assert coverage["current_season"] == max(coverage["seasons"])
    assert coverage["latest_completed_week"] >= 1


@pytest.mark.parametrize("view, key", [
    ("player_game", "player_id, game_id"),
    ("player_season", "player_id, season, season_type"),
    ("team_game", "team, game_id"),
    ("team_season", "team, season, season_type"),
    ("games", "game_id"),
    ("players", "player_id"),
    ("player_aliases", "player_id, alias_norm"),
])
def test_primary_keys_are_unique(live_store, view, key):
    rows = live_store.query(f"SELECT count(*) - count(DISTINCT ({key})) FROM {view}").rows
    assert rows == [(0,)]


def test_team_abbreviations_agree_across_views(live_store):
    teams = {r[0] for r in live_store.query("SELECT team_abbr FROM teams").rows}
    for view, column in [("games", "home_team"), ("games", "away_team"), ("plays", "posteam"),
                         ("player_game", "team"), ("team_game", "team"), ("rosters", "team")]:
        used = {r[0] for r in live_store.query(f"SELECT DISTINCT {column} FROM {view} WHERE {column} IS NOT NULL").rows}
        current = {r[0] for r in live_store.query(
            "SELECT DISTINCT home_team FROM games WHERE season = (SELECT max(season) FROM games)").rows}
        assert used <= teams and used <= current, f"{view}.{column}: {sorted(used - current)}"


def test_team_game_scores_match_games(live_store):
    mismatched = live_store.query("""
        SELECT count(*) FROM team_game t JOIN games g USING (game_id)
        WHERE t.outcome IS NOT NULL AND t.points_for + t.points_against <> g.home_score + g.away_score
    """).rows
    assert mismatched == [(0,)]


def test_season_totals_match_game_sums(live_store):
    diff = live_store.query("""
        SELECT count(*) FROM (
            SELECT player_id, season, season_type, sum(passing_yards) AS yards FROM player_game
            WHERE season = 2025 GROUP BY ALL
        ) g JOIN player_season s USING (player_id, season, season_type)
        WHERE g.yards <> s.passing_yards
    """).rows
    assert diff == [(0,)]


@pytest.mark.parametrize("name, display, position", [
    ("Josh Allen", "Josh Allen", "QB"),
    ("TJ Watt", "T.J. Watt", "OLB"),
    ("Christian McCaffery", "Christian McCaffrey", "RB"),
    ("CMC", "Christian McCaffrey", "RB"),
    ("Odell Beckham", "Odell Beckham Jr.", "WR"),
    ("Kenneth Walker", "Kenneth Walker III", "RB"),
])
def test_resolve_player_picks_the_obvious_player(live_store, name, display, position):
    best = resolve_player(live_store, name).best
    assert best is not None and (best.display_name, best.position) == (display, position)


@pytest.mark.parametrize("name", ["J.Allen", "Mike Williams", "Williams"])
def test_resolve_player_reports_ambiguity(live_store, name):
    resolution = resolve_player(live_store, name)
    assert resolution.best is None and len(resolution.candidates) > 1


def test_single_words_never_fuzzy_match(live_store):
    assert resolve_player(live_store, "Longest").candidates == []
