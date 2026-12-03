"""Build or refresh the DuckDB file from nflverse, then atomically swap it into place.

Readers never wait on a refresh: we copy the live file, update the copy, validate it, and
publish it. The configured path (data/nfl.duckdb) is a symlink to a versioned file
(data/nfl.<timestamp>.duckdb); publishing atomically repoints the symlink. Open readers keep
using the old version until nfldata.store notices the new target and reopens. Distinct file
names matter: DuckDB caches open databases by path within a process.

Closed seasons are downloaded once. Each run re-downloads only the current season and the
small static tables, compares content hashes, and skips the copy entirely when nothing changed.
"""

import fcntl
import hashlib
import logging
import os
import shutil
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import nflreadpy as nfl
import polars as pl
from nflreadpy.config import update_config

from nfldata import catalog, players
from nfldata.config import Settings, load_settings
from nfldata.sources import DATASETS, Dataset

logger = logging.getLogger(__name__)

VIEWS_DIR = Path(__file__).parent / "views"
VIEW_ORDER = [
    "teams", "games", "plays", "player_game", "player_season",
    "team_game", "team_season", "rosters", "players",
]

META_DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS meta;
CREATE TABLE IF NOT EXISTS meta.dataset_state (
    dataset VARCHAR, season INTEGER, row_count BIGINT, content_hash VARCHAR, loaded_at TIMESTAMP,
    PRIMARY KEY (dataset, season)
);
CREATE TABLE IF NOT EXISTS meta.refresh_runs (
    started_at TIMESTAMP, finished_at TIMESTAMP, mode VARCHAR, changed VARCHAR[], status VARCHAR
);
"""

STATIC_SEASON = 0
DEFINITIONS_KEY = "definitions"


@dataclass
class RefreshReport:
    mode: str
    changed: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    swapped: bool = False


@dataclass(frozen=True)
class _Target:
    dataset: Dataset
    season: int

    @property
    def label(self) -> str:
        return f"{self.dataset.name}:{self.season}" if self.dataset.seasonal else self.dataset.name


def seasons_in_scope(settings: Settings) -> list[int]:
    return list(range(settings.first_season, nfl.get_current_season() + 1))


@contextmanager
def _ingest_lock(db_path: Path):
    """Allow one refresh at a time per data directory; a second caller fails fast."""
    lock_path = db_path.with_suffix(".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    with open(lock_path, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"Another refresh holds {lock_path}")
        yield


def _content_hash(df: pl.DataFrame) -> str:
    """Order-insensitive fingerprint of a frame, used to skip rewriting unchanged data."""
    digest = hashlib.sha256(",".join(f"{c}:{t}" for c, t in df.schema.items()).encode())
    if df.height:
        row_hashes = df.hash_rows(seed=0).sort()
        digest.update(row_hashes.to_numpy().tobytes())
    return digest.hexdigest()


def _definitions_hash() -> str:
    """Fingerprint of everything derived from raw data, so a code deploy republishes the views."""
    digest = hashlib.sha256()
    sources = sorted(VIEWS_DIR.glob("*.sql")) + [players.MANUAL_ALIASES, Path(players.__file__)]

    for path in sources:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _version_path(live: Path) -> Path:
    stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime())
    return live.with_name(f"{live.stem}.{stamp}.{os.getpid()}{live.suffix}")


def publish(built: Path, live: Path, keep: int = 2) -> Path:
    """Atomically point `live` at `built`, then delete all but the newest `keep` versions.

    Deleting a version that a reader still has open is safe on Linux: the data stays readable
    until that reader closes it.
    """
    staging_link = live.with_name(f".{live.name}.link-{os.getpid()}")
    if staging_link.is_symlink() or staging_link.exists():
        staging_link.unlink()
    staging_link.symlink_to(built.name)
    os.replace(staging_link, live)

    versions = sorted(live.parent.glob(f"{live.stem}.*{live.suffix}"), key=lambda p: p.stat().st_mtime)
    for old in versions[:-keep]:
        if old != built:
            old.unlink()
    return built


def _read_state(path: Path) -> dict[tuple[str, int], str]:
    """(dataset, season) -> content hash recorded in the live file; empty for a fresh build."""
    if not path.exists():
        return {}

    con = duckdb.connect(str(path), read_only=True)
    try:
        rows = con.execute("SELECT dataset, season, content_hash FROM meta.dataset_state").fetchall()
    finally:
        con.close()
    return {(dataset, season): digest for dataset, season, digest in rows}


def _plan(seasons: list[int], current: int) -> tuple[list[_Target], list[_Target]]:
    """Split work into volatile targets (re-checked every run) and closed-season targets (loaded once)."""
    volatile, closed = [], []

    for dataset in DATASETS:
        if not dataset.seasonal:
            volatile.append(_Target(dataset, STATIC_SEASON))
            continue

        for season in seasons:
            if season < dataset.first_season:
                continue
            (volatile if season >= current else closed).append(_Target(dataset, season))

    return volatile, closed


def _table_columns(con: duckdb.DuckDBPyConnection, table: str) -> dict[str, str]:
    rows = con.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'raw' AND table_name = ?",
        [table],
    ).fetchall()
    return dict(rows)


def _write(con: duckdb.DuckDBPyConnection, target: _Target, df: pl.DataFrame) -> None:
    """Replace one season (or a whole static table) in raw.

    Columns new upstream are added to the table first; if a type change still breaks the insert,
    fall back to rebuilding the table with UNION BY NAME, which widens types.
    """
    table = target.dataset.table
    qualified = f"raw.{table}"
    existing = _table_columns(con, table)
    con.register("incoming", df.to_arrow())

    try:
        if not target.dataset.seasonal or not existing:
            con.execute(f"CREATE OR REPLACE TABLE {qualified} AS SELECT * FROM incoming")
            return

        incoming_types = dict(con.execute("SELECT column_name, column_type FROM (DESCRIBE incoming)").fetchall())
        con.execute("BEGIN")
        try:
            for column, data_type in incoming_types.items():
                if column not in existing:
                    con.execute(f'ALTER TABLE {qualified} ADD COLUMN "{column}" {data_type}')
            con.execute(f"DELETE FROM {qualified} WHERE season = ?", [target.season])
            con.execute(f"INSERT INTO {qualified} BY NAME SELECT * FROM incoming")
            con.execute("COMMIT")
        except duckdb.Error as e:
            con.execute("ROLLBACK")
            logger.warning("Rebuilding %s after insert failed: %s", qualified, e)
            con.execute(f"""
                CREATE OR REPLACE TABLE {qualified} AS
                SELECT * FROM {qualified} WHERE season <> {int(target.season)}
                UNION ALL BY NAME
                SELECT * FROM incoming
            """)
    finally:
        con.unregister("incoming")


def _record_state(con: duckdb.DuckDBPyConnection, dataset: str, season: int,
                  rows: int, content_hash: str) -> None:
    con.execute(
        "INSERT OR REPLACE INTO meta.dataset_state VALUES (?, ?, ?, ?, now())",
        [dataset, season, rows, content_hash],
    )


def _drop_out_of_scope(con: duckdb.DuckDBPyConnection, seasons: list[int]) -> None:
    """Remove seasons outside NFL_FIRST_SEASON..current so the file matches the config."""
    first, last = min(seasons), max(seasons)

    for dataset in DATASETS:
        if dataset.seasonal and _table_columns(con, dataset.table):
            con.execute(f"DELETE FROM raw.{dataset.table} WHERE season NOT BETWEEN ? AND ?", [first, last])

    con.execute(
        "DELETE FROM meta.dataset_state WHERE season <> ? AND season NOT BETWEEN ? AND ?",
        [STATIC_SEASON, first, last],
    )


def _build_views(con: duckdb.DuckDBPyConnection) -> None:
    con.execute((VIEWS_DIR / "_macros.sql").read_text())
    for name in VIEW_ORDER:
        con.execute((VIEWS_DIR / f"{name}.sql").read_text())


def _validate(con: duckdb.DuckDBPyConnection, seasons: list[int]) -> None:
    """Refuse to publish a file that is missing a season, has an unreadable view, or an undescribed column."""
    for name in catalog.queryable_views():
        con.execute(f"SELECT * FROM {name} LIMIT 1").fetchall()

    for view in ("plays", "player_game", "games"):
        present = {r[0] for r in con.execute(f"SELECT DISTINCT season FROM {view}").fetchall()}
        missing = [s for s in seasons if s not in present]
        if missing:
            raise RuntimeError(f"View {view} is missing seasons {missing}")

    if con.execute("SELECT count(*) FROM player_aliases").fetchone()[0] == 0:
        raise RuntimeError("player_aliases is empty")

    catalog.load_catalog(con)


def refresh(full: bool = False, settings: Settings | None = None) -> RefreshReport:
    """Bring the DuckDB file up to date. full=True rebuilds every season from scratch."""
    settings = settings or load_settings()
    live = settings.db_path
    work = _version_path(live)
    report = RefreshReport(mode="full" if full or not live.exists() else "incremental")

    # nflreadpy's in-memory cache would hide upstream updates from a long-running refresh loop.
    update_config(cache_mode="off")

    with _ingest_lock(live):
        started = time.time()
        seasons = seasons_in_scope(settings)
        state = {} if report.mode == "full" else _read_state(live)
        volatile, closed = _plan(seasons, max(seasons))

        # Volatile data is small (one season plus static tables): fetch it now to see if anything changed.
        pending: list[tuple[_Target, pl.DataFrame, str]] = []
        for target in volatile:
            df = target.dataset.load(target.season)
            digest = _content_hash(df)

            if state.get((target.dataset.name, target.season)) == digest:
                report.unchanged.append(target.label)
            else:
                pending.append((target, df, digest))

        missing_closed = [t for t in closed if (t.dataset.name, t.season) not in state]
        definitions = _definitions_hash()
        definitions_changed = state.get((DEFINITIONS_KEY, STATIC_SEASON)) != definitions

        if report.mode == "incremental" and not (pending or missing_closed or definitions_changed):
            logger.info("No upstream changes; keeping the live file")
            return report

        if report.mode == "incremental":
            shutil.copyfile(live, work)
        elif work.exists():
            work.unlink()

        con = duckdb.connect(str(work))
        try:
            con.execute(META_DDL)

            for target, df, digest in pending:
                _write(con, target, df)
                _record_state(con, target.dataset.name, target.season, df.height, digest)
                report.changed.append(target.label)
                logger.info("Loaded %s (%d rows)", target.label, df.height)

            # Closed seasons stream one at a time so a full history build stays within memory.
            for target in missing_closed:
                df = target.dataset.load(target.season)
                _write(con, target, df)
                _record_state(con, target.dataset.name, target.season, df.height, _content_hash(df))
                report.changed.append(target.label)
                logger.info("Loaded %s (%d rows)", target.label, df.height)

            if definitions_changed:
                _record_state(con, DEFINITIONS_KEY, STATIC_SEASON, 0, definitions)
                report.changed.append(DEFINITIONS_KEY)

            _drop_out_of_scope(con, seasons)
            _build_views(con)
            players.build_aliases(con)
            _validate(con, seasons)

            con.execute(
                "INSERT INTO meta.refresh_runs VALUES (to_timestamp(?), now(), ?, ?, 'ok')",
                [started, report.mode, report.changed],
            )
            con.execute("CHECKPOINT")
            con.close()

            publish(work, live)
            report.swapped = True
            logger.info("Published %s (%d datasets changed)", live, len(report.changed))
            return report

        except Exception:
            con.close()
            if work.exists():
                work.unlink()
            raise
