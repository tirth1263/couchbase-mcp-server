from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from mcp.server.fastmcp import FastMCP

from .config import get_settings, load_environment
from .couchbase_client import CouchbaseGateway, couchbase_error_payload, sample_queries

LOGGER = logging.getLogger("couchbase_mcp_server")
mcp = FastMCP("couchbase-mcp-server")
_gateway: CouchbaseGateway | None = None


def _get_gateway() -> CouchbaseGateway:
    global _gateway
    if _gateway is None:
        _gateway = CouchbaseGateway(get_settings())
    return _gateway


@mcp.tool()
def get_connection_summary() -> dict[str, Any]:
    """Return non-secret Couchbase connection settings for this MCP server."""

    return _get_gateway().connection_summary()


@mcp.tool()
def get_scopes_and_collections() -> dict[str, Any]:
    """List scopes and collections in the configured Couchbase bucket."""

    try:
        return {"scopes": _get_gateway().list_scopes_and_collections()}
    except Exception as exc:  # pragma: no cover - live database path
        LOGGER.exception("Failed to list Couchbase scopes and collections.")
        return couchbase_error_payload(exc)


@mcp.tool()
def run_sql_plus_plus_query(
    query: str,
    parameters: Mapping[str, Any] | None = None,
    max_rows: int = 50,
) -> dict[str, Any]:
    """Run a SQL++ query in the configured bucket/scope query context.

    The server is read-only by default. Set COUCHBASE_ALLOW_MUTATIONS=true to allow
    write statements.
    """

    try:
        bounded_max_rows = min(max(max_rows, 1), 200)
        return _get_gateway().run_query(query, parameters=parameters, max_rows=bounded_max_rows)
    except Exception as exc:  # pragma: no cover - live database path
        LOGGER.exception("Failed to run SQL++ query.")
        return couchbase_error_payload(exc)


@mcp.tool()
def get_document_by_id(
    collection_name: str,
    document_id: str,
    scope_name: str | None = None,
) -> dict[str, Any]:
    """Fetch a single document by collection and document ID."""

    try:
        return _get_gateway().get_document(collection_name, document_id, scope_name=scope_name)
    except Exception as exc:  # pragma: no cover - live database path
        LOGGER.exception("Failed to fetch Couchbase document.")
        return couchbase_error_payload(exc)


@mcp.tool()
def get_sample_queries() -> dict[str, Any]:
    """Return SQL++ examples for the travel-sample inventory scope."""

    return {"queries": sample_queries()}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Couchbase MCP stdio server.")
    parser.add_argument(
        "--env-file",
        default=None,
        help="Path to a dotenv file containing Couchbase and Nebius settings.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log level. Logs are written to stderr to keep stdout reserved for MCP.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    load_environment(args.env_file)
    LOGGER.info("Starting Couchbase MCP server over stdio.")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

