"""
Public /query API contract. The frontend mirrors these models in TypeScript,
so any change here is a breaking change for it: bump CONTRACT_VERSION and tell
the frontend owner.
"""
from typing import Literal, Optional, Union

from pydantic import BaseModel, Field

CONTRACT_VERSION = "1.0"

ColumnType = Literal["text", "int", "float", "pct", "season", "week", "date", "player", "team"]
ChartKind = Literal["bar", "line", "scatter", "none"]
ErrorCode = Literal[
    "ambiguous",
    "no_data",
    "invalid_sql",
    "provider",
    "timeout",
    "rate_limited",
    "bad_request",
]
Cell = Union[str, int, float, bool, None]


class PriorTurn(BaseModel):
    question: str
    sql: Optional[str] = None


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    include_sql: bool = False
    context: list[PriorTurn] = Field(default_factory=list, max_length=5, description="Earlier turns, oldest first, for follow-up questions")


class Column(BaseModel):
    key: str
    label: str
    type: ColumnType
    unit: Optional[str] = None
    decimals: Optional[int] = None


class ChartSpec(BaseModel):
    kind: ChartKind
    x: str
    y: Union[str, list[str]]
    series: Optional[str] = None
    label: Optional[str] = None
    title: Optional[str] = None
    subtitle: Optional[str] = None
    invertY: bool = False


class Chip(BaseModel):
    label: str
    value: str


class PlayerEntity(BaseModel):
    gsis_id: str
    name: str
    position: Optional[str] = None
    team: Optional[str] = None
    headshot_url: Optional[str] = None


class TeamEntity(BaseModel):
    abbr: str
    name: str
    color: Optional[str] = None
    color2: Optional[str] = None
    logo_url: Optional[str] = None


class Entities(BaseModel):
    players: list[PlayerEntity] = Field(default_factory=list)
    teams: list[TeamEntity] = Field(default_factory=list)


class Timing(BaseModel):
    llm_ms: float = 0.0
    db_ms: float = 0.0
    total_ms: float = 0.0


class QueryError(BaseModel):
    code: ErrorCode
    message: str
    options: list[str] = Field(default_factory=list, description="For 'ambiguous': rephrased questions the user can pick")


class QueryResponse(BaseModel):
    contract_version: str = CONTRACT_VERSION
    success: bool
    question: str
    answer: Optional[str] = None
    interpretation: list[Chip] = Field(default_factory=list)
    columns: list[Column] = Field(default_factory=list)
    rows: list[dict[str, Cell]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    chart: Optional[ChartSpec] = None
    entities: Entities = Field(default_factory=Entities)
    suggestions: list[str] = Field(default_factory=list)
    sql: Optional[str] = None
    timing: Timing = Field(default_factory=Timing)
    error: Optional[QueryError] = None
