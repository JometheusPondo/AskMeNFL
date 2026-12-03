"""
The question-to-answer pipeline behind POST /query.

  1. analyze   resolve players, teams, seasons in code (analysis.py)
  2. plan      the model writes SQL plus answer/chart hints as JSON (prompts.py, plan.py)
  3. validate  structural SQL check against the view allowlist (sqlguard.py)
  4. execute   read-only, time-limited, row-capped (backend.py)
  5. repair    on a parse/validation/database error or an empty result, the
               model gets the error and tries again, up to MAX_ATTEMPTS calls
  6. present   typed columns, chart spec, answer sentence, entities (presentation.py)
"""
import asyncio
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from query_engine import prompts
from query_engine.analysis import Analysis, TeamIndex, analyze
from query_engine.backend import DataBackend, QueryFailed, QueryTimeout, Rows
from query_engine.contract import (
    Chip, Entities, PlayerEntity, QueryError, QueryRequest, QueryResponse, TeamEntity, Timing,
)
from query_engine.grounding import render_conventions, render_schema
from query_engine.llm import LLMClient, LLMError
from query_engine.plan import Plan, PlanError, parse_plan
from query_engine.presentation import build_columns, choose_chart, fill_answer, to_cell
from query_engine.sqlguard import validate_sql

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "45"))
QUERY_TIMEOUT_S = float(os.getenv("QUERY_TIMEOUT_S", "10"))
MAX_ROWS = 500


@dataclass
class _Run:
    """Mutable bookkeeping for one question."""
    llm_ms: float = 0.0
    db_ms: float = 0.0
    attempts: int = 0
    plan: Optional[Plan] = None
    sql: Optional[str] = None
    rows: Optional[Rows] = None
    problems: list[str] = field(default_factory=list)


class QueryEngine:
    def __init__(self, backend: DataBackend, llm: LLMClient, teams: TeamIndex, current_season: int):
        self._backend = backend
        self._llm = llm
        self._teams = teams
        self._current_season = current_season
        self._examples = prompts.load_examples()
        catalog = backend.catalog()
        self._system = prompts.system_prompt(
            render_schema(catalog, backend.queryable_views()),
            render_conventions(catalog),
        )

    @classmethod
    async def create(cls, backend: DataBackend, llm: LLMClient) -> "QueryEngine":
        """Load the team directory and current season from the data layer."""
        catalog = backend.catalog()
        current = int(os.getenv("CURRENT_SEASON") or catalog.get("coverage", {}).get("current_season") or 0)
        if not current:
            raise ValueError("Current season unknown: catalog coverage has no current_season and CURRENT_SEASON is unset")

        team_rows = await backend.run("SELECT team_abbr, team_name, team_nick FROM teams", QUERY_TIMEOUT_S, 1000)
        active = await backend.run(
            f"SELECT DISTINCT home_team FROM games WHERE season = {current}", QUERY_TIMEOUT_S, 1000
        )
        teams = TeamIndex(team_rows.dicts(), {r[0] for r in active.rows})
        return cls(backend, llm, teams, current)

    @property
    def system_prompt(self) -> str:
        return self._system

    @property
    def llm(self) -> LLMClient:
        return self._llm

    async def answer(self, request: QueryRequest) -> QueryResponse:
        started = time.perf_counter()
        run = _Run()
        question = request.question.strip()

        analysis = await asyncio.to_thread(analyze, question, self._backend, self._teams, self._current_season)
        if analysis.ambiguous and not request.context:
            return self._finish(request, run, started, analysis, error=self._ambiguous_error(question, analysis))

        facts = prompts.facts_text(analysis, self._current_season)
        examples = prompts.pick_examples(question, self._examples)
        base_prompt = prompts.user_prompt(question, facts, examples, request.context)
        error = await self._plan_and_run(base_prompt, run)

        response = self._finish(request, run, started, analysis, error=error)
        return await self._attach_entities(response, {ref.player.player_id for ref in analysis.players})

    async def _plan_and_run(self, base_prompt: str, run: _Run) -> Optional[QueryError]:
        """Ask, validate, execute; feed each failure back to the model until it works or attempts run out."""
        user_prompt = base_prompt

        while run.attempts < MAX_ATTEMPTS:
            run.attempts += 1
            llm_started = time.perf_counter()
            try:
                reply = await self._llm.complete_json(self._system, user_prompt, LLM_TIMEOUT_S)
            except LLMError as e:
                logger.error("LLM call failed: %s", e)
                return QueryError(code="provider", message="The language model is unavailable right now. Please try again shortly.")
            finally:
                run.llm_ms += (time.perf_counter() - llm_started) * 1000

            try:
                run.plan = parse_plan(reply.text)
            except PlanError as e:
                run.problems.append(str(e))
                user_prompt = prompts.repair_prompt(base_prompt, None, str(e))
                continue

            if run.plan.status == "clarify":
                return QueryError(code="ambiguous", message=run.plan.message or "Can you be more specific?", options=run.plan.options[:4])
            if run.plan.status == "decline":
                return QueryError(code="no_data", message=run.plan.message or "That question can't be answered from this data.")

            guard = validate_sql(run.plan.sql or "", self._backend.queryable_views())
            run.sql = guard.sql or run.plan.sql
            if not guard.ok:
                run.problems.append(guard.error or "invalid SQL")
                user_prompt = prompts.repair_prompt(base_prompt, run.plan.sql, f"SQL rejected: {guard.error}")
                continue

            try:
                run.rows = await self._backend.run(guard.sql, QUERY_TIMEOUT_S, MAX_ROWS)
                run.db_ms += run.rows.elapsed_ms
            except QueryTimeout:
                run.problems.append("timeout")
                user_prompt = prompts.repair_prompt(base_prompt, guard.sql, f"The query took longer than {QUERY_TIMEOUT_S:g}s. Narrow it (filter seasons first, aggregate views instead of plays).")
                continue
            except QueryFailed as e:
                run.problems.append(str(e))
                user_prompt = prompts.repair_prompt(base_prompt, guard.sql, f"Database error: {e}")
                continue

            if not run.rows.rows:
                run.problems.append("no rows")
                user_prompt = prompts.repair_prompt(base_prompt, guard.sql, "The query returned no rows. Check player_id, season, season_type and other filters; if the data truly has no match, reply with status decline.")
                continue

            return None

        return self._exhausted_error(run)

    def _exhausted_error(self, run: _Run) -> QueryError:
        last = run.problems[-1] if run.problems else "unknown"
        if last == "no rows":
            return QueryError(code="no_data", message="No games or players matched that question.")
        if last == "timeout":
            return QueryError(code="timeout", message="That question took too long to answer. Try a narrower season range.")

        logger.warning("Gave up after %d attempts: %s", run.attempts, run.problems)
        return QueryError(code="invalid_sql", message="I couldn't build a working query for that question. Try rephrasing it.")

    def _ambiguous_error(self, question: str, analysis: Analysis) -> QueryError:
        amb = analysis.ambiguous[0]
        options = [
            question.replace(amb.mention, f"{c.display_name} ({c.position}, {c.team})", 1)
            for c in amb.candidates if c.position and c.team
        ]
        names = ", ".join(f"{c.display_name} ({c.position}, {c.team})" for c in amb.candidates)
        return QueryError(code="ambiguous", message=f"\"{amb.mention}\" could be several players: {names}.", options=options[:4])

    def _finish(self, request: QueryRequest, run: _Run, started: float, analysis: Analysis, error: Optional[QueryError]) -> QueryResponse:
        timing = Timing(llm_ms=round(run.llm_ms, 1), db_ms=round(run.db_ms, 1), total_ms=round((time.perf_counter() - started) * 1000, 1))
        chips = self._chips(analysis, run.plan)
        sql = run.sql if request.include_sql else None
        logger.info("query=%r attempts=%d error=%s timing=%s", request.question, run.attempts, error.code if error else None, timing.model_dump())

        if error is not None:
            return QueryResponse(success=False, question=request.question, interpretation=chips, sql=sql, timing=timing, error=error)

        plan, result = run.plan, run.rows
        rows = [{k: to_cell(v) for k, v in zip(result.columns, r)} for r in result.rows]
        columns, rows = build_columns(result.columns, rows, plan.columns)

        return QueryResponse(
            success=True,
            question=request.question,
            answer=fill_answer(plan.answer_template, columns, rows),
            interpretation=chips,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=result.truncated,
            chart=choose_chart(plan.chart, columns, rows),
            entities=Entities(),
            suggestions=plan.suggestions[:3],
            sql=sql,
            timing=timing,
        )

    def _chips(self, analysis: Analysis, plan: Optional[Plan]) -> list[Chip]:
        chips: list[Chip] = []
        if analysis.seasons:
            chips.append(Chip(label="Seasons", value=analysis.seasons.label))
        chips.append(Chip(label="Games", value="Playoffs" if analysis.postseason else "Regular season"))
        for ref in analysis.players:
            p = ref.player
            chips.append(Chip(label="Player", value=f"{p.display_name} ({p.position}, {p.team})"))
        for team in analysis.teams:
            chips.append(Chip(label="Team", value=team.name))
        for note in (plan.assumptions if plan else [])[:4]:
            chips.append(Chip(label="Assumed", value=note))

        return chips

    async def _attach_entities(self, response: QueryResponse, resolved_ids: set[str]) -> QueryResponse:
        """Fill headshots and team colours for the players and teams that appear in the result."""
        if not response.success:
            return response

        player_ids = set(resolved_ids)
        team_abbrs: set[str] = set()
        for col in response.columns:
            values = {r.get(col.key) for r in response.rows if isinstance(r.get(col.key), str)}
            if col.key in ("player_id", "gsis_id") or col.key.endswith("_player_id"):
                player_ids |= values
            elif col.type == "team":
                team_abbrs |= values

        response.entities = Entities(
            players=await self._players(player_ids),
            teams=await self._teams_info(team_abbrs),
        )
        return response

    async def _players(self, ids: set[str]) -> list[PlayerEntity]:
        if not ids:
            return []

        id_list = ", ".join(_quote(i) for i in sorted(ids)[:100])
        rows = await self._backend.run(
            f"SELECT player_id, display_name, position, team, headshot_url FROM players WHERE player_id IN ({id_list})",
            QUERY_TIMEOUT_S, 100,
        )
        return [PlayerEntity(gsis_id=r["player_id"], name=r["display_name"], position=r["position"], team=r["team"], headshot_url=r["headshot_url"]) for r in rows.dicts()]

    async def _teams_info(self, abbrs: set[str]) -> list[TeamEntity]:
        if not abbrs:
            return []

        abbr_list = ", ".join(_quote(a) for a in sorted(abbrs)[:40])
        rows = await self._backend.run(
            f"SELECT team_abbr, team_name, team_color, team_color2, team_logo_espn FROM teams WHERE team_abbr IN ({abbr_list})",
            QUERY_TIMEOUT_S, 40,
        )
        return [TeamEntity(abbr=r["team_abbr"], name=r["team_name"], color=r["team_color"], color2=r["team_color2"], logo_url=r["team_logo_espn"]) for r in rows.dicts()]


def _quote(value: Any) -> str:
    return "'" + str(value).replace("'", "''") + "'"
