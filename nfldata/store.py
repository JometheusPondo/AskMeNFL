"""Read-only, concurrent access to the DuckDB file.

Each query runs on its own cursor in a worker thread, so a slow query never blocks the
event loop or other queries. The connection is locked down (no file or network access,
settings frozen), queries are interrupted after a timeout, and results are capped.
When a refresh swaps in a new file, the next query opens it and the old connection is
closed once its in-flight queries finish. Versions are told apart by the symlink's target
(see nfldata.ingest.publish); a plain file path also works but is only opened once per process.
"""

import asyncio
import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import duckdb

from nfldata.config import Settings, load_settings

logger = logging.getLogger(__name__)


class QueryTimeout(Exception):
    pass


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool
    elapsed_ms: float

    def dicts(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, row)) for row in self.rows]


class _Generation:
    """One open read-only connection to one version of the file, with an in-flight query count."""

    def __init__(self, target: str, settings: Settings):
        self.identity = target
        self.connection = duckdb.connect(target, read_only=True, config={
            "enable_external_access": False,
            "autoload_known_extensions": False,
            "memory_limit": settings.query_memory_limit,
            "threads": settings.query_threads,
            "lock_configuration": True,
        })
        self.in_flight = 0
        self.retired = False

    def close_if_idle(self) -> None:
        if self.retired and self.in_flight == 0:
            self.connection.close()


class NflStore:
    def __init__(self, settings: Optional[Settings] = None):
        self._settings = settings or load_settings()
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(self._settings.max_concurrent_queries)
        self._current: Optional[_Generation] = None

    @property
    def path(self) -> Path:
        return self._settings.db_path

    def is_available(self) -> bool:
        return self.path.exists()

    def _checkout(self) -> _Generation:
        """Return the generation for the file currently on disk, reopening after a swap."""
        with self._lock:
            target = os.path.realpath(self.path)

            if self._current is None or self._current.identity != target:
                previous = self._current
                self._current = _Generation(target, self._settings)
                logger.info("Opened %s", target)

                if previous is not None:
                    previous.retired = True
                    previous.close_if_idle()

            self._current.in_flight += 1
            return self._current

    def _release(self, generation: _Generation) -> None:
        with self._lock:
            generation.in_flight -= 1
            generation.close_if_idle()

    def query(self, sql: str, params: Optional[dict | list] = None, timeout_s: float = 10.0,
              max_rows: int = 5000) -> QueryResult:
        """Run one read-only statement. Raises QueryTimeout, or duckdb.Error for bad SQL."""
        with self._slots:
            generation = self._checkout()
            cursor = generation.connection.cursor()
            timed_out = threading.Event()

            def interrupt() -> None:
                timed_out.set()
                cursor.interrupt()

            timer = threading.Timer(timeout_s, interrupt)
            started = time.perf_counter()

            try:
                timer.start()
                cursor.execute(sql, params)
                columns = [d[0] for d in cursor.description] if cursor.description else []
                rows = cursor.fetchmany(max_rows + 1) if columns else []
            except duckdb.InterruptException as e:
                if timed_out.is_set():
                    raise QueryTimeout(f"Query exceeded {timeout_s:g}s") from e
                raise
            finally:
                timer.cancel()
                cursor.close()
                self._release(generation)

            return QueryResult(
                columns=columns,
                rows=rows[:max_rows],
                truncated=len(rows) > max_rows,
                elapsed_ms=round((time.perf_counter() - started) * 1000, 1),
            )

    async def aquery(self, sql: str, params: Optional[dict | list] = None, timeout_s: float = 10.0,
                     max_rows: int = 5000) -> QueryResult:
        """Async wrapper: runs query() in a worker thread so the event loop stays free."""
        return await asyncio.to_thread(self.query, sql, params, timeout_s, max_rows)

    def freshness(self) -> dict[str, Any]:
        """When each dataset last changed, for /status and for answers that say 'as of'."""
        result = self.query("""
            SELECT dataset, season, row_count, loaded_at FROM meta.dataset_state
            WHERE dataset <> 'definitions' ORDER BY dataset, season
        """)
        latest = self.query("SELECT max(season), max(week) FILTER (WHERE season = (SELECT max(season) FROM games) AND is_played) FROM games")
        season, week = latest.rows[0]
        return {"latest_season": season, "latest_completed_week": week, "datasets": result.dicts()}

    def close(self) -> None:
        with self._lock:
            if self._current is not None:
                self._current.retired = True
                self._current.close_if_idle()
                self._current = None
