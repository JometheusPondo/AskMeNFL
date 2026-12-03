#!/bin/bash
set -euo pipefail

export DATA_DIR="${DATA_DIR:-/app/data}"
export NFL_DUCKDB_PATH="${NFL_DUCKDB_PATH:-$DATA_DIR/nfl.duckdb}"
export LOG_DIR="${LOG_DIR:-/app/logs}"
mkdir -p "$DATA_DIR" "$LOG_DIR"

# The database lives on the data volume, so restarts reuse it. Only an empty volume triggers a full build.
if [ ! -e "$NFL_DUCKDB_PATH" ]; then
    echo "No NFL database at $NFL_DUCKDB_PATH; building it (a few minutes)"
    python -m nfldata refresh --full
else
    echo "NFL database found at $NFL_DUCKDB_PATH"
fi

# Catch up on anything published while the container was down, without delaying startup.
python -m nfldata refresh >> "$LOG_DIR/nfldata-refresh.log" 2>&1 &

# Then refresh every NFL_REFRESH_INTERVAL_HOURS. Refreshes publish a new file; the API picks it up on its next query.
python -m nfldata loop >> "$LOG_DIR/nfldata-refresh.log" 2>&1 &

exec uvicorn main:app --host 0.0.0.0 --port 8000
