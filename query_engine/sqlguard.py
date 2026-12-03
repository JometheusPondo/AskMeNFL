"""
Structural SQL validation for model-written queries.

The database connection is already read-only; this is the second layer. It
parses the SQL with sqlglot (DuckDB dialect) and accepts only a single
read query whose tables are on an allowlist of views and whose functions
cannot reach files, the network, settings, or catalog internals. Because it
works on the parse tree, column names such as qb_dropback or play_deleted
are never mistaken for statements.
"""
from dataclasses import dataclass
from typing import Optional

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

DIALECT = "duckdb"

_QUERY_ROOTS = (exp.Select, exp.Union, exp.Intersect, exp.Except)

_FORBIDDEN_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge,
    exp.Create, exp.Drop, exp.Alter, exp.TruncateTable,
    exp.Command, exp.Pragma, exp.Copy, exp.Set, exp.Use,
    exp.Attach, exp.Detach, exp.Transaction, exp.Commit, exp.Rollback,
    exp.Into, exp.LoadData,
)

_FORBIDDEN_FUNCTION_NAMES = {
    "glob", "getenv", "query", "query_table", "sniff_csv", "current_setting",
    "load", "install", "checkpoint", "force_checkpoint", "export_database",
    "system", "shell", "read_blob", "read_text",
}
_FORBIDDEN_FUNCTION_PREFIXES = (
    "read_", "duckdb_", "pragma_", "sqlite_", "parquet_", "iceberg_",
    "delta_", "postgres_", "mysql_", "http", "s3_", "json_execute",
)
_FORBIDDEN_FUNCTION_SUFFIXES = ("_scan",)


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    sql: Optional[str] = None
    error: Optional[str] = None


def _function_name(node: exp.Expression) -> str:
    if isinstance(node, exp.Anonymous):
        return str(node.this).lower()

    return node.sql_name().lower()


def _is_forbidden_function(name: str) -> bool:
    if name in _FORBIDDEN_FUNCTION_NAMES:
        return True

    return name.startswith(_FORBIDDEN_FUNCTION_PREFIXES) or name.endswith(_FORBIDDEN_FUNCTION_SUFFIXES)


def _cte_names(tree: exp.Expression) -> set[str]:
    return {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}


def validate_sql(sql: str, allowed_tables: set[str]) -> GuardResult:
    """Accept one read-only query over allowed_tables; return it re-rendered for DuckDB."""
    if not sql or not sql.strip():
        return GuardResult(ok=False, error="Empty SQL")

    try:
        statements = [s for s in sqlglot.parse(sql, read=DIALECT) if s is not None]
    except ParseError as e:
        return GuardResult(ok=False, error=f"SQL does not parse: {e.errors[0]['description'] if e.errors else e}")

    if len(statements) != 1:
        return GuardResult(ok=False, error=f"Expected exactly one statement, got {len(statements)}")

    tree = statements[0]
    if not isinstance(tree, _QUERY_ROOTS):
        return GuardResult(ok=False, error=f"Only SELECT queries are allowed, got {tree.key.upper()}")

    for node in tree.walk():
        if isinstance(node, _FORBIDDEN_NODES):
            return GuardResult(ok=False, error=f"Statement type {node.key.upper()} is not allowed")

    for func in tree.find_all(exp.Func):
        name = _function_name(func)
        if _is_forbidden_function(name):
            return GuardResult(ok=False, error=f"Function {name}() is not allowed")

    allowed = {t.lower() for t in allowed_tables}
    ctes = _cte_names(tree)
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        if not name:
            return GuardResult(ok=False, error="Table functions are not allowed in FROM")

        if table.catalog or (table.db and table.db.lower() != "main"):
            return GuardResult(ok=False, error=f"Schema-qualified table {table.sql(dialect=DIALECT)} is not allowed")

        if name not in allowed and name not in ctes:
            return GuardResult(ok=False, error=f"Unknown table {table.name}. Allowed: {', '.join(sorted(allowed))}")

    return GuardResult(ok=True, sql=tree.sql(dialect=DIALECT))
