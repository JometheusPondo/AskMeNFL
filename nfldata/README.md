# nfldata: the NFL data layer

Pulls NFL data from [nflverse](https://github.com/nflverse) with `nflreadpy`, stores it in one
DuckDB file, and serves read-only queries to the API without one slow query blocking the rest.

## Commands

```bash
python -m nfldata refresh          # build or update data/nfl.duckdb (first build ~5 min, later ~10 s)
python -m nfldata refresh --full   # rebuild every season from scratch
python -m nfldata loop             # refresh every NFL_REFRESH_INTERVAL_HOURS (start.sh runs this)
python -m nfldata catalog --live   # print the schema description with live column types
python -m nfldata resolve "TJ Watt" --season 2025
pytest tests/nfldata               # unit tests; data tests skip until a database exists
```

## Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `NFL_DUCKDB_PATH` | `$DATA_DIR/nfl.duckdb` | Database path (a symlink to the current version) |
| `DATA_DIR` | `data` | Used when `NFL_DUCKDB_PATH` is not set |
| `NFL_FIRST_SEASON` | `1999` | Earliest season to load; set 2024 or so for a quick dev build |
| `NFL_REFRESH_INTERVAL_HOURS` | `6` | Refresh loop interval |
| `NFL_QUERY_MEMORY_LIMIT` | `1GB` | DuckDB memory cap for API queries |
| `NFL_QUERY_THREADS` | `2` | DuckDB threads per query connection |
| `NFL_MAX_CONCURRENT_QUERIES` | `4` | Queries running at once; more wait their turn |

## What is in the database

Queryable views (described column by column in `schema.yaml`):

| View | One row per |
|---|---|
| `plays` | play (curated ~150 of nflverse's 372 play-by-play columns) |
| `player_game` | player per game |
| `player_season` | player per season per season type (REG/POST) |
| `team_game` | team per game, with final score and W/L/T |
| `team_season` | team per season per season type, with record and points |
| `games` | game (schedule, score, betting lines, venue, weather) |
| `players` | player (bio, draft, games played) |
| `player_aliases` | player name spelling, normalized for lookup |
| `rosters` | player per team per week (2002 onward) |
| `teams` | team |

Everything else lives in the `raw` schema (nflverse tables as downloaded) and `meta` schema
(refresh bookkeeping) and is not meant for generated SQL. Team abbreviations are normalized to
the current franchise in every view (Raiders are `LV` in every season).

## How refresh works

1. Closed seasons are downloaded once. Each run re-downloads the current season and the two
   static tables (players, teams) and compares content hashes with what is stored.
2. If nothing changed and the view definitions are the same, the run ends there.
3. Otherwise it copies the current file to a new versioned file (`nfl.<timestamp>.duckdb`),
   applies the changes, rebuilds views and the alias table, and validates: every view must be
   readable, every season present, and every column described in `schema.yaml`.
4. It then repoints the `nfl.duckdb` symlink at the new file in one atomic step and keeps the
   previous version. A failed run deletes its copy and leaves the live file alone.

## How reads work

`NflStore` opens the file read-only with file and network access disabled and settings locked,
so a query cannot read local files, fetch URLs, or turn those protections back on. Each query
gets its own cursor in a worker thread (`aquery` for async code), is interrupted after
`timeout_s`, and returns at most `max_rows` rows. When the symlink points at a new version, the
next query opens it; the old connection closes once its in-flight queries finish.

```python
from nfldata.store import NflStore
from nfldata.players import resolve_player

store = NflStore()
allen = resolve_player(store, "Josh Allen").best          # None when the name is ambiguous
result = await store.aquery(
    "SELECT season, passing_yards FROM player_season WHERE player_id = $id AND season_type = 'REG'",
    {"id": allen.player_id},
)
```

## Adding a column or view

Edit the SQL in `views/`, describe every new column in `schema.yaml`, and run
`python -m nfldata refresh`. The refresh refuses to publish if a column is undescribed.
Nicknames go in `aliases_manual.csv`.
