from __future__ import annotations

import re

MUTATING_STATEMENTS = {
    "alter",
    "build",
    "create",
    "delete",
    "drop",
    "execute",
    "grant",
    "infer",
    "insert",
    "merge",
    "prepare",
    "revoke",
    "update",
    "upsert",
}

_LEADING_COMMENT_RE = re.compile(
    r"""
    \A
    (?:
        \s+
        |--[^\n]*(?:\n|\Z)
        |/\*.*?\*/
    )*
    """,
    re.DOTALL | re.VERBOSE,
)


def first_statement_keyword(query: str) -> str:
    """Return the first SQL++ statement keyword after leading comments/whitespace."""

    stripped = _LEADING_COMMENT_RE.sub("", query).lstrip()
    match = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", stripped)
    return match.group(1).lower() if match else ""


def is_mutating_query(query: str) -> bool:
    return first_statement_keyword(query) in MUTATING_STATEMENTS

