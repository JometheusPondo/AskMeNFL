"""
The model's reply, parsed and validated into a typed plan. Hint fields
(column types, chart kind) stay loose strings here; presentation.py checks
them against the contract and falls back to its own rules.
"""
import json
import re
from typing import Literal, Optional, Union

from pydantic import BaseModel, Field, ValidationError


class ColumnHint(BaseModel):
    label: Optional[str] = None
    type: Optional[str] = None
    unit: Optional[str] = None
    decimals: Optional[int] = None


class ChartHint(BaseModel):
    kind: str
    x: Optional[str] = None
    y: Optional[Union[str, list[str]]] = None
    series: Optional[str] = None
    title: Optional[str] = None
    subtitle: Optional[str] = None
    invertY: bool = False


class Plan(BaseModel):
    status: Literal["answer", "clarify", "decline"] = "answer"
    message: Optional[str] = None
    options: list[str] = Field(default_factory=list)
    sql: Optional[str] = None
    assumptions: list[str] = Field(default_factory=list)
    answer_template: Optional[str] = None
    columns: dict[str, ColumnHint] = Field(default_factory=dict)
    chart: Optional[ChartHint] = None
    suggestions: list[str] = Field(default_factory=list)


class PlanError(Exception):
    """The model's reply was not a usable plan."""


def parse_plan(text: str) -> Plan:
    """Parse a JSON plan, tolerating a ```json fence around it."""
    body = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", body, re.DOTALL)
    if fenced:
        body = fenced.group(1)
    elif not body.startswith("{"):
        start, end = body.find("{"), body.rfind("}")
        if start == -1 or end <= start:
            raise PlanError("Reply contained no JSON object")
        body = body[start:end + 1]

    try:
        plan = Plan.model_validate(json.loads(body))
    except (json.JSONDecodeError, ValidationError) as e:
        raise PlanError(f"Reply was not a valid plan: {e}") from e

    if plan.status == "answer" and not (plan.sql and plan.sql.strip()):
        raise PlanError("Plan has status 'answer' but no SQL")

    return plan
