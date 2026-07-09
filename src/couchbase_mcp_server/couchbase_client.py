from __future__ import annotations

import base64
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from couchbase.auth import PasswordAuthenticator
from couchbase.cluster import Cluster
from couchbase.exceptions import CouchbaseException
from couchbase.options import ClusterOptions, QueryOptions

from .config import Settings
from .sql_safety import is_mutating_query


def _to_jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return {"base64": base64.b64encode(value).decode("ascii")}
    return value


class CouchbaseGateway:
    """Small Couchbase SDK wrapper used by MCP tools."""

    def __init__(self, settings: Settings):
        self.settings = settings
        auth = PasswordAuthenticator(
            settings.couchbase_username,
            settings.couchbase_password.get_secret_value(),
        )
        self.cluster = Cluster.connect(settings.couchbase_host, ClusterOptions(auth))
        self.cluster.wait_until_ready(
            timedelta(seconds=settings.couchbase_connect_timeout_seconds)
        )
        self.bucket = self.cluster.bucket(settings.couchbase_bucket_name)

    def connection_summary(self) -> dict[str, str | bool | int]:
        return self.settings.safe_summary

    def list_scopes_and_collections(self) -> list[dict[str, Any]]:
        manager = self.bucket.collections()
        scopes = manager.get_all_scopes()
        return [
            {
                "scope": scope.name,
                "collections": sorted(collection.name for collection in scope.collections),
            }
            for scope in scopes
        ]

    def run_query(
        self,
        query: str,
        parameters: Mapping[str, Any] | None = None,
        max_rows: int = 50,
    ) -> dict[str, Any]:
        if not self.settings.couchbase_allow_mutations and is_mutating_query(query):
            raise PermissionError(
                "Mutating SQL++ statements are disabled. Set COUCHBASE_ALLOW_MUTATIONS=true "
                "only if this server should allow writes."
            )

        options = QueryOptions(
            query_context=self.settings.query_context,
            named_parameters=dict(parameters or {}),
            timeout=timedelta(seconds=self.settings.couchbase_query_timeout_seconds),
        )
        result = self.cluster.query(query, options)

        rows: list[Any] = []
        for row in result:
            rows.append(_to_jsonable(row))
            if len(rows) >= max_rows:
                break

        metadata = result.metadata()
        metrics = metadata.metrics() if metadata else None
        return {
            "query": query,
            "query_context": self.settings.query_context,
            "row_count": len(rows),
            "max_rows": max_rows,
            "rows": rows,
            "metrics": _to_jsonable(metrics) if metrics else None,
        }

    def get_document(
        self,
        collection_name: str,
        document_id: str,
        scope_name: str | None = None,
    ) -> dict[str, Any]:
        scope = self.bucket.scope(scope_name or self.settings.couchbase_scope_name)
        collection = scope.collection(collection_name)
        result = collection.get(document_id)
        return {
            "bucket": self.settings.couchbase_bucket_name,
            "scope": scope_name or self.settings.couchbase_scope_name,
            "collection": collection_name,
            "document_id": document_id,
            "content": _to_jsonable(result.content_as[dict]),
            "cas": str(result.cas),
        }


def couchbase_error_payload(exc: Exception) -> dict[str, str]:
    if isinstance(exc, CouchbaseException):
        return {"error_type": type(exc).__name__, "message": str(exc)}
    return {"error_type": type(exc).__name__, "message": str(exc)}


def sample_queries() -> list[dict[str, str]]:
    return [
        {
            "name": "Top hotels by aggregate rating",
            "query": (
                "SELECT `name`, `city`, `country`, `reviews`.`ratings`.`Overall` AS `overall_rating` "
                "FROM `hotel` "
                "WHERE `reviews`.`ratings`.`Overall` IS NOT MISSING "
                "ORDER BY `overall_rating` DESC "
                "LIMIT 5;"
            ),
        },
        {
            "name": "Airports near San Francisco",
            "query": (
                "SELECT `airportname`, `city`, `faa`, `geo` "
                "FROM `airport` "
                "WHERE LOWER(`city`) = 'san francisco' "
                "LIMIT 10;"
            ),
        },
        {
            "name": "Routes between two airports",
            "query": (
                "SELECT `airline`, `sourceairport`, `destinationairport`, `stops` "
                "FROM `route` "
                "WHERE `sourceairport` = $source_airport "
                "AND `destinationairport` = $destination_airport "
                "LIMIT 10;"
            ),
        },
    ]

