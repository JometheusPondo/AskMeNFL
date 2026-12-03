"""Runtime settings for the data layer, read from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: Path
    first_season: int
    refresh_interval_hours: float
    query_memory_limit: str
    query_threads: int
    max_concurrent_queries: int


def load_settings() -> Settings:
    """Build settings from env vars; NFL_DUCKDB_PATH wins over DATA_DIR."""
    data_dir = Path(os.getenv("DATA_DIR", "data"))
    db_path = Path(os.getenv("NFL_DUCKDB_PATH", str(data_dir / "nfl.duckdb")))

    return Settings(
        db_path=db_path,
        first_season=int(os.getenv("NFL_FIRST_SEASON", "1999")),
        refresh_interval_hours=float(os.getenv("NFL_REFRESH_INTERVAL_HOURS", "6")),
        query_memory_limit=os.getenv("NFL_QUERY_MEMORY_LIMIT", "1GB"),
        query_threads=int(os.getenv("NFL_QUERY_THREADS", "2")),
        max_concurrent_queries=int(os.getenv("NFL_MAX_CONCURRENT_QUERIES", "4")),
    )
