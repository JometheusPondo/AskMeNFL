"""Typed loading of eval/questions.yaml and eval/expected.json."""
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

EVAL_DIR = Path(__file__).parent
QUESTIONS_PATH = EVAL_DIR / "questions.yaml"
EXPECTED_PATH = EVAL_DIR / "expected.json"

DEFAULT_TOLERANCE = 0.05


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    question: str
    gold_sql: str
    keys: list[str]
    match: str
    rows: Optional[int] = None
    live: bool = False
    tolerance: float = DEFAULT_TOLERANCE
    chart: Optional[str] = None
    error_codes: list[str] = field(default_factory=list)


def load_cases(path: Path = QUESTIONS_PATH) -> list[Case]:
    with open(path) as handle:
        raw = yaml.safe_load(handle)["cases"]

    cases = [Case(**entry) for entry in raw]
    ids = [c.id for c in cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"Duplicate case ids: {sorted(duplicates)}")

    return cases


def load_expected(path: Path = EXPECTED_PATH) -> dict[str, list[list[Any]]]:
    if not path.exists():
        return {}

    with open(path) as handle:
        return json.load(handle)


def gold_answer(case: Case, columns: list[str], rows: list[tuple]) -> list[tuple]:
    """The key values of the gold rows the case checks."""
    missing = [k for k in case.keys if k not in columns]
    if missing:
        raise ValueError(f"{case.id}: gold query lacks key columns {missing}")

    index = [columns.index(k) for k in case.keys]
    picked = [tuple(row[i] for i in index) for row in rows]
    return picked[: case.rows] if case.rows else picked
