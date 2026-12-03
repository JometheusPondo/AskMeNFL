import pytest

from query_engine.analysis import TeamIndex, parse_postseason, parse_seasons, position_hint

CURRENT = 2026


@pytest.mark.parametrize("question, first, last", [
    ("Who led in passing yards in 2023?", 2023, 2023),
    ("Henry rushing yards from 2019 to 2021", 2019, 2021),
    ("Hurts TDs between 2021 and 2024", 2021, 2024),
    ("rushing leaders 2018-2020", 2018, 2020),
    ("most receiving yards since 2020", 2020, 2026),
    ("rushing leaders over the last 3 seasons", 2024, 2026),
    ("sacks leader last season", 2025, 2025),
    ("passing leader this season", 2026, 2026),
    ("who leads so far", 2026, 2026),
    ("Mahomes TDs in '22", 2022, 2022),
    ("career passing touchdowns", None, None),
    ("highest single game sack count all-time", None, None),
])
def test_parse_seasons(question, first, last):
    scope = parse_seasons(question, CURRENT)
    assert scope is not None
    assert (scope.first, scope.last) == (first, last)


def test_no_season_stated():
    assert parse_seasons("Who has the most sacks?", CURRENT) is None


def test_week_number_is_not_a_season():
    assert parse_seasons("passing yards in week 12", CURRENT) is None


def test_postseason():
    assert parse_postseason("most yards in the 2023 playoffs")
    assert parse_postseason("Super Bowl passing records")
    assert not parse_postseason("regular season sacks")


def test_position_hint():
    assert "QB" in position_hint("Josh Allen passing yards")
    assert "QB" not in position_hint("Josh Allen sacks 2023") or "DE" in position_hint("Josh Allen sacks 2023")


TEAMS = [
    {"team_abbr": "DET", "team_name": "Detroit Lions", "team_nick": "Lions"},
    {"team_abbr": "NYG", "team_name": "New York Giants", "team_nick": "Giants"},
    {"team_abbr": "NYJ", "team_name": "New York Jets", "team_nick": "Jets"},
    {"team_abbr": "NO", "team_name": "New Orleans Saints", "team_nick": "Saints"},
    {"team_abbr": "OAK", "team_name": "Oakland Raiders", "team_nick": "Raiders"},
    {"team_abbr": "LV", "team_name": "Las Vegas Raiders", "team_nick": "Raiders"},
]
ACTIVE = {"DET", "NYG", "NYJ", "NO", "LV"}


def test_team_names_and_nicknames():
    index = TeamIndex(TEAMS, ACTIVE)
    assert [t.abbr for t in index.find("Detroit Lions record in 2023")] == ["DET"]
    assert [t.abbr for t in index.find("lions vs giants")] == ["DET", "NYG"]
    assert [t.abbr for t in index.find("Raiders wins")] == ["LV"]


def test_shared_city_is_not_a_team():
    index = TeamIndex(TEAMS, ACTIVE)
    assert index.find("best New York quarterback") == []


def test_abbreviations_only_in_capitals():
    index = TeamIndex(TEAMS, ACTIVE)
    assert [t.abbr for t in index.find("NO passing yards")] == ["NO"]
    assert index.find("no passing yards") == []
