"""The nflverse datasets we ingest, and where each one lands in the raw schema."""

from dataclasses import dataclass
from typing import Callable, Optional

import nflreadpy as nfl
import polars as pl


@dataclass(frozen=True)
class Dataset:
    """One nflverse dataset. Seasonal datasets are fetched and replaced one season at a time."""

    name: str
    table: str
    seasonal: bool
    load: Callable[[Optional[int]], pl.DataFrame]
    first_season: int = 1999


def _season_summary(loader: Callable, season: int) -> pl.DataFrame:
    """Stack regular-season and postseason totals for one season, tagged by season_type."""
    frames = []

    for level, season_type in (("reg", "REG"), ("post", "POST")):
        try:
            df = loader([season], summary_level=level)
        except ConnectionError as e:
            # Postseason files are not published until the playoffs start.
            if season_type == "POST" and "404" in str(e):
                continue
            raise

        if df.height:
            frames.append(df.with_columns(pl.lit(season_type).alias("season_type")))

    return pl.concat(frames, how="diagonal_relaxed") if frames else pl.DataFrame()


DATASETS: list[Dataset] = [
    Dataset("pbp", "pbp", True, lambda s: nfl.load_pbp([s])),
    Dataset("player_stats_week", "player_stats_week", True,
            lambda s: nfl.load_player_stats([s], summary_level="week")),
    Dataset("player_stats_season", "player_stats_season", True,
            lambda s: _season_summary(nfl.load_player_stats, s)),
    Dataset("team_stats_week", "team_stats_week", True,
            lambda s: nfl.load_team_stats([s], summary_level="week")),
    Dataset("team_stats_season", "team_stats_season", True,
            lambda s: _season_summary(nfl.load_team_stats, s)),
    Dataset("schedules", "schedules", True, lambda s: nfl.load_schedules([s])),
    Dataset("rosters_weekly", "rosters_weekly", True, lambda s: nfl.load_rosters_weekly([s]),
            first_season=2002),
    Dataset("players", "players", False, lambda _s: nfl.load_players()),
    Dataset("teams", "teams", False, lambda _s: nfl.load_teams()),
]
