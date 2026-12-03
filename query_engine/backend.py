"""
What the engine needs from the data layer, as an explicit interface.

Production uses the nfldata package (NflStore, load_catalog, resolve_player).
Tests can supply any object with the same shape.
"""
from dataclasses import dataclass
from typing import Any, Optional, Protocol


class QueryTimeout(Exception):
    """The query ran past its time budget and was interrupted."""


class QueryFailed(Exception):
    """The database rejected or failed the query (bad column, type error, ...)."""


@dataclass(frozen=True)
class Rows:
    columns: list[str]
    rows: list[tuple]
    truncated: bool
    elapsed_ms: float

    def dicts(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, row)) for row in self.rows]


@dataclass(frozen=True)
class PlayerCandidate:
    player_id: str
    display_name: str
    position: Optional[str]
    team: Optional[str]
    games: int
    score: float
    exact: bool = True


@dataclass(frozen=True)
class PlayerMatch:
    """Ranked candidates for one name; best is None when no candidate clearly wins."""
    candidates: list[PlayerCandidate]
    best: Optional[PlayerCandidate]


class DataBackend(Protocol):
    async def run(self, sql: str, timeout_s: float, max_rows: int) -> Rows: ...

    def catalog(self) -> dict[str, Any]: ...

    def queryable_views(self) -> set[str]: ...

    def resolve_player(self, name: str, season: Optional[int] = None) -> PlayerMatch: ...


class NflDataBackend:
    """Adapter over the nfldata package owned by the data layer."""

    def __init__(self, store=None):
        from nfldata.catalog import load_catalog, queryable_views
        from nfldata.store import NflStore

        self._store = store or NflStore()
        self._catalog = load_catalog(self._store)
        self._views = set(queryable_views())

    @property
    def store(self):
        return self._store

    async def run(self, sql: str, timeout_s: float, max_rows: int) -> Rows:
        from nfldata.store import QueryTimeout as StoreTimeout

        try:
            result = await self._store.aquery(sql, timeout_s=timeout_s, max_rows=max_rows)
        except StoreTimeout as e:
            raise QueryTimeout(str(e)) from e
        except Exception as e:
            raise QueryFailed(str(e)) from e

        return Rows(list(result.columns), [tuple(r) for r in result.rows], bool(result.truncated), float(result.elapsed_ms))

    def catalog(self) -> dict[str, Any]:
        return self._catalog

    def refresh_catalog(self) -> None:
        from nfldata.catalog import load_catalog

        self._catalog = load_catalog(self._store)

    def queryable_views(self) -> set[str]:
        return self._views

    def resolve_player(self, name: str, season: Optional[int] = None) -> PlayerMatch:
        from nfldata.players import normalize_name, resolve_player

        resolution = resolve_player(self._store, name, season=season)
        wanted = normalize_name(name)

        def convert(c) -> PlayerCandidate:
            exact = normalize_name(c.matched_alias) == wanted
            return PlayerCandidate(c.player_id, c.display_name, c.position, c.team, c.games_in_scope, c.score, exact)

        candidates = [convert(c) for c in resolution.candidates]
        best = convert(resolution.best) if resolution.best else None
        return PlayerMatch(candidates, best)
