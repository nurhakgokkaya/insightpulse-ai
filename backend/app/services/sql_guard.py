"""Strict read-only SQL guardrail preventing SQL injection and table escape."""

import re

_CODE_FENCE_RE = re.compile(r"^```(?:sql)?\s*|\s*```$", re.IGNORECASE)
_STRING_LITERAL_RE = re.compile(r"'(?:''|[^'])*'")

_FORBIDDEN_KEYWORDS = frozenset(
    {
        "DROP",
        "DELETE",
        "UPDATE",
        "INSERT",
        "ALTER",
        "CREATE",
        "REPLACE",
        "TRUNCATE",
        "ATTACH",
        "DETACH",
        "PRAGMA",
        "VACUUM",
        "GRANT",
        "REVOKE",
        "COPY",
        "EXECUTE",
        "EXEC",
        "INTO",
        "UNION",
    }
)

_FORBIDDEN_IDENTIFIERS = frozenset(
    {
        "sqlite_master",
        "sqlite_schema",
        "sqlite_temp_master",
        "pg_catalog",
        "information_schema",
        "datasets",
        "analyses",
    }
)

_CTE_NAME_RE = re.compile(r"(?:WITH|,)\s+\"?([a-zA-Z_][a-zA-Z0-9_]*)\"?\s+AS\s*\(", re.IGNORECASE)
_TABLE_REF_RE = re.compile(r"\b(?:FROM|JOIN)\s+\"?([a-zA-Z_][a-zA-Z0-9_.]*)\"?", re.IGNORECASE)
_LIMIT_RE = re.compile(r"\bLIMIT\s+\d+\b", re.IGNORECASE)
_SAFE_ALLOWED_TABLE_RE = re.compile(r"^ds_[0-9a-f]{12}$")


def validate_read_only_sql(sql: str, allowed_table: str, max_limit: int = 200) -> str:
    """Validate SQL is a single read-only query touching only allowed_table."""
    if not _SAFE_ALLOWED_TABLE_RE.match(allowed_table):
        raise ValueError("Invalid target table identifier.")

    cleaned = _CODE_FENCE_RE.sub("", (sql or "").strip()).strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    if not cleaned:
        raise ValueError("SQL query is empty.")
    if ";" in cleaned:
        raise ValueError("Multiple SQL statements are not allowed.")
    if "--" in cleaned or "/*" in cleaned or "*/" in cleaned:
        raise ValueError("SQL comments are not allowed.")

    # Strip single-quoted string literals before lexical inspection.
    unquoted = _STRING_LITERAL_RE.sub("''", cleaned)
    upper_start = unquoted.lstrip().upper()
    if not (upper_start.startswith("SELECT ") or upper_start.startswith("WITH ")):
        raise ValueError("Only read-only SELECT or WITH queries are permitted.")

    words = re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b", unquoted)
    for word in words:
        if word.upper() in _FORBIDDEN_KEYWORDS:
            raise ValueError(f"Forbidden SQL keyword detected: {word.upper()}")
        if word.lower() in _FORBIDDEN_IDENTIFIERS:
            raise ValueError(f"Access to restricted table or catalog is blocked: {word}")

    cte_names = {m.group(1).lower() for m in _CTE_NAME_RE.finditer(unquoted)}
    table_refs = [m.group(1).lower() for m in _TABLE_REF_RE.finditer(unquoted)]
    if not table_refs:
        raise ValueError("Query must reference the active dataset table.")

    allowed_lower = allowed_table.lower()
    for ref in table_refs:
        if ref == allowed_lower or ref in cte_names:
            continue
        raise ValueError(f"Unauthorized table reference: {ref}")

    if not _LIMIT_RE.search(unquoted):
        cleaned = f"{cleaned} LIMIT {int(max_limit)}"

    return cleaned
