"""Command line: python -m nfldata {refresh,loop,catalog,resolve}."""

import argparse
import json
import logging
import sys
import time

from nfldata import catalog, ingest
from nfldata.config import load_settings
from nfldata.players import resolve_player
from nfldata.store import NflStore

logger = logging.getLogger("nfldata")


def _refresh(args: argparse.Namespace) -> int:
    report = ingest.refresh(full=args.full)
    print(json.dumps({"mode": report.mode, "swapped": report.swapped,
                      "changed": report.changed, "unchanged": report.unchanged}, indent=2))
    return 0


def _loop(args: argparse.Namespace) -> int:
    """Refresh forever. A failed run is logged and retried next interval; the live file is untouched."""
    interval_s = (args.interval_hours or load_settings().refresh_interval_hours) * 3600

    while True:
        time.sleep(interval_s)
        try:
            report = ingest.refresh()
            logger.info("Refresh %s: changed=%s", "published" if report.swapped else "skipped", report.changed)
        except Exception:
            logger.exception("Refresh failed; keeping the current file")


def _catalog(args: argparse.Namespace) -> int:
    store = NflStore() if args.live else None
    rendered = catalog.dump(catalog.load_catalog(store), fmt=args.format)

    if args.out:
        with open(args.out, "w") as handle:
            handle.write(rendered)
    else:
        sys.stdout.write(rendered)
    return 0


def _resolve(args: argparse.Namespace) -> int:
    resolution = resolve_player(NflStore(), args.name, season=args.season, position=args.position)
    print(json.dumps({
        "query": resolution.query,
        "best": resolution.best.player_id if resolution.best else None,
        "candidates": [c.__dict__ for c in resolution.candidates],
    }, indent=2, default=str))
    return 0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    parser = argparse.ArgumentParser(prog="nfldata")
    commands = parser.add_subparsers(dest="command", required=True)

    refresh = commands.add_parser("refresh", help="Update the DuckDB file from nflverse")
    refresh.add_argument("--full", action="store_true", help="Rebuild every season from scratch")
    refresh.set_defaults(run=_refresh)

    loop = commands.add_parser("loop", help="Refresh on a fixed interval")
    loop.add_argument("--interval-hours", type=float)
    loop.set_defaults(run=_loop)

    export = commands.add_parser("catalog", help="Print the schema description")
    export.add_argument("--live", action="store_true", help="Fill column types from the DuckDB file")
    export.add_argument("--format", choices=["yaml", "json"], default="yaml")
    export.add_argument("--out")
    export.set_defaults(run=_catalog)

    resolve = commands.add_parser("resolve", help="Look up a player by name")
    resolve.add_argument("name")
    resolve.add_argument("--season", type=int)
    resolve.add_argument("--position")
    resolve.set_defaults(run=_resolve)

    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
