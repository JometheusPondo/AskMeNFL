"""
Run the question engine over the eval set and score it.

    python -m eval.run                      # live model from LLM_PROVIDER / LLM_MODEL
    python -m eval.run --oracle             # gold SQL as the "model": checks the pipeline and test set
    python -m eval.run --ids lead-pass-yds-2023 names-cmc-nickname-2023
    python -m eval.run --category names --concurrency 2

Prints one line per case and a summary by category, and writes a JSON
report to eval/reports/ (git-ignored) for comparing models or prompt changes.
"""
import argparse
import asyncio
import datetime as dt
import json
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from typing import Optional

from eval.cases import EVAL_DIR, Case, gold_answer, load_cases, load_expected
from eval.compare import check, values_match
from query_engine.backend import DataBackend, NflDataBackend
from query_engine.contract import QueryRequest, QueryResponse
from query_engine.engine import QueryEngine
from query_engine.llm import LLMClient, client_from_env

REPORTS_DIR = EVAL_DIR / "reports"


@dataclass
class Outcome:
    id: str
    category: str
    passed: bool
    reason: str
    gold_drift: Optional[str]
    chart_expected: Optional[str]
    chart_got: Optional[str]
    error_code: Optional[str]
    sql: Optional[str]
    seconds: float


def make_backend() -> DataBackend:
    return NflDataBackend()


async def run_gold(backend: DataBackend, case: Case) -> tuple[list[str], list[tuple]]:
    result = await backend.run(case.gold_sql, 60.0, 1000)
    return result.columns, result.rows


def _drift(case: Case, gold: list[tuple], pinned: Optional[list[list]]) -> Optional[str]:
    if pinned is None:
        return None

    same = len(gold) == len(pinned) and all(
        len(g) == len(p) and all(values_match(pv, gv, case.tolerance) for gv, pv in zip(g, p))
        for g, p in zip(gold, pinned)
    )
    return None if same else f"gold now {[list(g) for g in gold]}, pinned {pinned}"


def _score(case: Case, response: QueryResponse, gold: list[tuple]) -> tuple[bool, str]:
    if case.match == "error":
        if response.success:
            return False, "engine answered; expected it to decline or ask"
        if case.error_codes and response.error.code not in case.error_codes:
            return False, f"error code {response.error.code}, expected one of {case.error_codes}"
        return True, ""

    if not response.success:
        return False, f"engine error {response.error.code}: {response.error.message}"

    verdict = check(case.match, gold, response.rows, case.tolerance)
    return verdict.passed, verdict.reason


async def run_case(engine: QueryEngine, backend: DataBackend, case: Case, pinned: Optional[list[list]]) -> Outcome:
    started = time.perf_counter()
    gold: list[tuple] = []
    drift = None

    if case.match != "error":
        columns, rows = await run_gold(backend, case)
        gold = gold_answer(case, columns, rows)
        drift = _drift(case, gold, pinned)

    response = await engine.answer(QueryRequest(question=case.question, include_sql=True))
    passed, reason = _score(case, response, gold)

    return Outcome(
        id=case.id,
        category=case.category,
        passed=passed,
        reason=reason,
        gold_drift=drift,
        chart_expected=case.chart,
        chart_got=response.chart.kind if response.chart else None,
        error_code=response.error.code if response.error else None,
        sql=response.sql,
        seconds=round(time.perf_counter() - started, 2),
    )


def _print_summary(outcomes: list[Outcome], label: str) -> None:
    by_category: dict[str, list[Outcome]] = defaultdict(list)
    for o in outcomes:
        by_category[o.category].append(o)

    print(f"\n{label}")
    for category, items in sorted(by_category.items()):
        passed = sum(o.passed for o in items)
        print(f"  {category:<16} {passed:>3}/{len(items)}")

    total = sum(o.passed for o in outcomes)
    print(f"  {'TOTAL':<16} {total:>3}/{len(outcomes)}  ({100 * total / max(len(outcomes), 1):.0f}%)")

    charted = [o for o in outcomes if o.chart_expected]
    if charted:
        right = sum(o.chart_got == o.chart_expected for o in charted)
        print(f"  {'chart choice':<16} {right:>3}/{len(charted)}")

    drifted = [o for o in outcomes if o.gold_drift]
    if drifted:
        print(f"\n  GOLD DRIFT in {len(drifted)} case(s); the data or a gold query changed. Re-check, then `python -m eval.pin`:")
        for o in drifted:
            print(f"    {o.id}: {o.gold_drift}")


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="eval.run")
    parser.add_argument("--oracle", action="store_true", help="Answer with gold SQL instead of a model")
    parser.add_argument("--ids", nargs="*", help="Only these case ids")
    parser.add_argument("--category", help="Only this category")
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args(argv)

    cases = load_cases()
    if args.ids:
        cases = [c for c in cases if c.id in set(args.ids)]
    if args.category:
        cases = [c for c in cases if c.category == args.category]

    backend = make_backend()
    if args.oracle:
        from eval.oracle import OracleLLM

        llm: LLMClient = OracleLLM(load_cases())
    else:
        llm = client_from_env()

    engine = await QueryEngine.create(backend, llm)
    expected = load_expected()
    gate = asyncio.Semaphore(args.concurrency)

    async def guarded(case: Case) -> Outcome:
        async with gate:
            outcome = await run_case(engine, backend, case, expected.get(case.id))
            mark = "PASS" if outcome.passed else "FAIL"
            print(f"{mark} {outcome.id:<40} {outcome.seconds:>6.1f}s  {outcome.reason}", flush=True)
            return outcome

    outcomes = await asyncio.gather(*(guarded(c) for c in cases))
    label = f"model={llm.name}:{getattr(llm, '_model', '')}  cases={len(outcomes)}"
    _print_summary(outcomes, label)

    REPORTS_DIR.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    report = REPORTS_DIR / f"{stamp}-{llm.name}.json"
    report.write_text(json.dumps({"label": label, "outcomes": [asdict(o) for o in outcomes]}, indent=1))
    print(f"\nReport: {report}")

    errors = Counter(o.error_code for o in outcomes if o.error_code)
    if errors:
        print(f"Engine error codes: {dict(errors)}")

    return 0 if all(o.passed for o in outcomes) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
