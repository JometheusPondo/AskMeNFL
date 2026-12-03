import pytest

from eval.cases import load_cases
from eval.compare import check, normalize_text, values_match
from query_engine.plan import PlanError, parse_plan
from query_engine.prompts import load_examples
from query_engine.ratelimit import Limits, RateLimiter
from query_engine.sqlguard import validate_sql

VIEWS = {"plays", "player_game", "player_season", "team_game", "team_season", "games", "players", "teams", "rosters"}


def test_eval_set_is_well_formed():
    cases = load_cases()
    assert 50 <= len(cases) <= 100
    for case in cases:
        assert case.match in {"top", "set", "error"}
        if case.match != "error":
            assert case.keys, case.id
            assert validate_sql(case.gold_sql, VIEWS).ok, case.id


def test_examples_are_valid_and_not_eval_questions():
    eval_questions = {normalize_text(c.question) for c in load_cases()}
    for example in load_examples():
        assert normalize_text(example["question"]) not in eval_questions
        assert validate_sql(example["sql"], VIEWS).ok, example["question"]


def test_compare_ignores_column_names_and_formatting():
    gold = [("T.J. Watt", 22.5)]
    engine = [{"name": "TJ Watt", "team": "PIT", "sacks": "22.5"}]
    assert check("top", gold, engine, 0.05).passed
    assert not check("top", [("T.J. Watt", 21.0)], engine, 0.05).passed


def test_values_match_suffixes_and_tolerance():
    assert values_match("Odell Beckham Jr.", "Odell Beckham", 0.05)
    assert values_match(4624, 4624.0, 0.05)
    assert not values_match(4624, 4600, 0.05)


def test_parse_plan_variants():
    assert parse_plan('```json\n{"status": "answer", "sql": "SELECT 1"}\n```').sql == "SELECT 1"
    assert parse_plan('Here you go: {"status": "decline", "message": "no"}').status == "decline"
    with pytest.raises(PlanError):
        parse_plan('{"status": "answer"}')
    with pytest.raises(PlanError):
        parse_plan("no json here")


def test_rate_limiter_minute_and_day():
    now = [0.0]
    limiter = RateLimiter(clock=lambda: now[0])
    limits = Limits(per_minute=2, per_day=3)

    assert limiter.check("a", limits).allowed
    assert limiter.check("a", limits).allowed
    blocked = limiter.check("a", limits)
    assert not blocked.allowed and 0 < blocked.retry_after_s <= 61
    assert limiter.check("b", limits).allowed

    now[0] = 61
    assert limiter.check("a", limits).allowed
    now[0] = 130
    assert not limiter.check("a", limits).allowed
    now[0] = 86401
    assert limiter.check("a", limits).allowed
