import threading
import time

import duckdb
import pytest

from nfldata.config import Settings
from nfldata.ingest import publish
from nfldata.store import NflStore, QueryTimeout

SLOW_SQL = "SELECT count(*) FROM range(10000000000) a"


def _settings(path) -> Settings:
    return Settings(db_path=path, first_season=1999, refresh_interval_hours=6,
                    query_memory_limit="512MB", query_threads=1, max_concurrent_queries=4)


def _write_db(path, value: int) -> None:
    con = duckdb.connect(str(path))
    con.execute(f"CREATE TABLE t AS SELECT {value} AS v, range AS n FROM range(100)")
    con.close()


def _publish_version(live, version: int) -> None:
    built = live.with_name(f"nfl.v{version}.duckdb")
    _write_db(built, version)
    publish(built, live)


@pytest.fixture
def store(tmp_path):
    path = tmp_path / "nfl.duckdb"
    _publish_version(path, 1)
    store = NflStore(_settings(path))
    yield store
    store.close()


def test_row_cap_marks_truncation(store):
    result = store.query("SELECT n FROM t ORDER BY n", max_rows=10)
    assert len(result.rows) == 10
    assert result.truncated


def test_timeout_interrupts_query(store):
    started = time.perf_counter()
    with pytest.raises(QueryTimeout):
        store.query(SLOW_SQL, timeout_s=0.5)
    assert time.perf_counter() - started < 5


def test_slow_query_does_not_block_fast_query(store):
    errors = []

    def slow():
        try:
            store.query(SLOW_SQL, timeout_s=3)
        except QueryTimeout:
            pass
        except Exception as e:
            errors.append(e)

    worker = threading.Thread(target=slow)
    worker.start()
    time.sleep(0.2)

    started = time.perf_counter()
    assert store.query("SELECT max(v) FROM t").rows == [(1,)]
    assert time.perf_counter() - started < 1

    worker.join()
    assert not errors


def test_writes_and_file_access_are_refused(store, tmp_path):
    with pytest.raises(duckdb.Error):
        store.query("CREATE TABLE x AS SELECT 1")
    with pytest.raises(duckdb.Error):
        store.query(f"SELECT * FROM read_csv('{tmp_path / 'nope.csv'}')")
    with pytest.raises(duckdb.Error):
        store.query("SET enable_external_access = true")


def test_reopens_after_atomic_swap(store, tmp_path):
    assert store.query("SELECT max(v) FROM t").rows == [(1,)]

    _publish_version(store.path, 2)

    assert store.query("SELECT max(v) FROM t").rows == [(2,)]


def test_swap_mid_query_lets_old_query_finish(store, tmp_path):
    results = []
    worker = threading.Thread(target=lambda: results.append(
        store.query("SELECT max(v), count(*) FROM t, range(20000000)", timeout_s=30).rows))
    worker.start()
    time.sleep(0.1)

    _publish_version(store.path, 3)

    assert store.query("SELECT max(v) FROM t").rows == [(3,)]
    worker.join()
    assert results and results[0][0][0] == 1


def test_publish_keeps_two_versions(tmp_path):
    live = tmp_path / "nfl.duckdb"
    for version in range(1, 5):
        _publish_version(live, version)

    assert sorted(p.name for p in tmp_path.glob("nfl.*.duckdb")) == ["nfl.v3.duckdb", "nfl.v4.duckdb"]
    assert live.resolve().name == "nfl.v4.duckdb"
