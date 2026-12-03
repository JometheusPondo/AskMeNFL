import pytest

from query_engine.sqlguard import validate_sql

VIEWS = {"plays", "player_game", "player_season", "games", "players", "teams"}


@pytest.mark.parametrize("sql", [
    "SELECT qb_dropback, play_deleted FROM plays WHERE \"desc\" ILIKE '%drop%'",
    "WITH x AS (SELECT * FROM plays) SELECT * FROM x",
    "SELECT a FROM plays UNION ALL SELECT b FROM player_game",
    "SELECT * FROM main.plays",
    "FROM plays SELECT epa LIMIT 5",
    "SELECT p.display_name FROM plays pl JOIN players p ON p.player_id = pl.passer_player_id",
])
def test_accepts_read_queries(sql):
    assert validate_sql(sql, VIEWS).ok


@pytest.mark.parametrize("sql, reason", [
    ("DROP TABLE plays", "Only SELECT"),
    ("SELECT 1; DROP TABLE plays", "exactly one statement"),
    ("DELETE FROM plays", "Only SELECT"),
    ("SELECT * INTO t FROM plays", "INTO"),
    ("COPY plays TO 'x.csv'", "Only SELECT"),
    ("ATTACH 'x.db'", "Only SELECT"),
    ("PRAGMA database_list", "Only SELECT"),
    ("SET threads = 1", "Only SELECT"),
    ("INSTALL httpfs", "Only SELECT"),
    ("SELECT * FROM read_csv('/etc/passwd')", "read_csv"),
    ("SELECT * FROM read_parquet('https://x/y.parquet')", "read_parquet"),
    ("SELECT getenv('HOME')", "getenv"),
    ("SELECT * FROM duckdb_settings()", "duckdb_settings"),
    ("SELECT * FROM raw.pbp", "Schema-qualified"),
    ("SELECT * FROM information_schema.tables", "Schema-qualified"),
    ("SELECT * FROM player_aliases_secret", "Unknown table"),
    ("SELECT * FROM '/etc/passwd'", "Unknown table"),
    ("", "Empty"),
    ("SELEC * FROM plays", ""),
])
def test_rejects(sql, reason):
    result = validate_sql(sql, VIEWS)
    assert not result.ok
    assert reason in (result.error or "")
