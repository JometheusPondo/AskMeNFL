from query_engine.plan import ChartHint, ColumnHint
from query_engine.presentation import build_columns, choose_chart, fill_answer


def _cols(rows, hints=None):
    return build_columns(list(rows[0]), [dict(r) for r in rows], hints or {})


def test_types_and_units():
    rows = [{"player_display_name": "Tua Tagovailoa", "season": 2023, "passing_yards": 4624, "epa_per_play": 0.123}]
    columns, _ = _cols(rows)
    types = {c.key: c.type for c in columns}
    assert types == {"player_display_name": "player", "season": "season", "passing_yards": "int", "epa_per_play": "float"}
    assert next(c for c in columns if c.key == "passing_yards").unit == "yds"


def test_pct_fraction_scaled_to_100():
    rows = [{"player": "A", "cmp_pct": 0.672}]
    columns, out = _cols(rows, {"cmp_pct": ColumnHint(type="pct")})
    assert out[0]["cmp_pct"] == 67.2
    assert columns[1].unit == "%"


def test_pct_already_scaled_untouched():
    rows = [{"player": "A", "completion_pct": 67.2}]
    _, out = _cols(rows)
    assert out[0]["completion_pct"] == 67.2


def test_bad_type_hint_falls_back():
    rows = [{"team": "DET", "wins": 12}]
    columns, _ = _cols(rows, {"team": ColumnHint(type="int"), "wins": ColumnHint(type="banana")})
    assert [c.type for c in columns] == ["team", "int"]


def test_chart_rules_bar_for_leaderboard():
    rows = [{"player": f"P{i}", "yds": 100 - i} for i in range(5)]
    columns, rows = _cols(rows)
    chart = choose_chart(None, columns, rows)
    assert (chart.kind, chart.x, chart.y) == ("bar", "player", "yds")


def test_chart_rules_line_for_seasons_with_series():
    rows = [{"season": s, "player": p, "yds": s - 2000} for s in (2019, 2020, 2021) for p in ("A", "B")]
    columns, rows = _cols(rows)
    chart = choose_chart(None, columns, rows)
    assert (chart.kind, chart.x, chart.series) == ("line", "season", "player")


def test_chart_none_for_single_row():
    columns, rows = _cols([{"player": "A", "yds": 1}])
    assert choose_chart(ChartHint(kind="bar", x="player", y="yds"), columns, rows).kind == "none"


def test_chart_hint_with_unknown_column_is_ignored():
    rows = [{"player": f"P{i}", "yds": i} for i in range(3)]
    columns, rows = _cols(rows)
    chart = choose_chart(ChartHint(kind="scatter", x="player", y="nope"), columns, rows)
    assert chart.kind == "bar"


def test_fill_answer():
    rows = [{"player": "Tua Tagovailoa", "yds": 4624, "ypa": 8.256}]
    columns, rows = _cols(rows, {"ypa": ColumnHint(decimals=1)})
    assert fill_answer("{player} threw for {yds} yards ({ypa} per attempt).", columns, rows) == "Tua Tagovailoa threw for 4,624 yards (8.3 per attempt)."
    assert fill_answer("{player} had {missing}", columns, rows) is None
