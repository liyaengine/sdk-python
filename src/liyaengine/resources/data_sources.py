from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, cast
from urllib.parse import quote

from .._http import HttpClient


@dataclass(frozen=True)
class DataSourceRun:
    """One sync of a data source: what it did to the documents."""

    id: str
    status: str
    """`running`, `completed` or `failed`."""
    trigger: str
    """`manual` or `automatic`."""
    started_at: str
    completed_at: Optional[str]
    added: Optional[int]
    updated: Optional[int]
    unchanged: Optional[int]
    removed: Optional[int]
    failed: Optional[int]
    truncated: Optional[bool]
    """True when the run did not read the whole source. Nothing is removed on a partial read."""
    error_message: Optional[str]
    problems: List[str]
    """The first few per-item problems."""

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "DataSourceRun":
        return cls(
            id=data["id"],
            status=data["status"],
            trigger=data.get("trigger", "manual"),
            started_at=data["started_at"],
            completed_at=data.get("completed_at"),
            added=data.get("added"),
            updated=data.get("updated"),
            unchanged=data.get("unchanged"),
            removed=data.get("removed"),
            failed=data.get("failed"),
            truncated=data.get("truncated"),
            error_message=data.get("error_message"),
            problems=data.get("problems") or [],
        )


@dataclass(frozen=True)
class DataSource:
    id: str
    name: str
    provider: str
    """`postgres`, `mysql`, `s3`, `rest_api`, `web_crawl` or `app`."""
    status: str
    error_message: Optional[str]
    location: Optional[str]
    """Where it reads from, for a person to recognise it."""
    config: Dict[str, Any]
    """The source's settings. Credentials are never included."""
    has_secret: bool
    """Whether credentials are saved. They are never returned."""
    collection_ids: List[str]
    category: Optional[str]
    indexing: Optional[Dict[str, Any]]
    frequency: str
    delete_missing: bool
    next_sync_at: Optional[str]
    last_synced_at: Optional[str]
    doc_count: int
    syncing: bool
    created_at: str
    last_run: Optional[DataSourceRun]

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "DataSource":
        run = data.get("last_run")
        return cls(
            id=data["id"],
            name=data["name"],
            provider=data["provider"],
            status=data["status"],
            error_message=data.get("error_message"),
            location=data.get("location"),
            config=data.get("config") or {},
            has_secret=data.get("has_secret", False),
            collection_ids=data.get("collection_ids") or [],
            category=data.get("category"),
            indexing=data.get("indexing"),
            frequency=data.get("frequency", "manual"),
            delete_missing=data.get("delete_missing", True),
            next_sync_at=data.get("next_sync_at"),
            last_synced_at=data.get("last_synced_at"),
            doc_count=data.get("doc_count", 0),
            syncing=data.get("syncing", False),
            created_at=data["created_at"],
            last_run=DataSourceRun._from_dict(run) if run else None,
        )


@dataclass(frozen=True)
class DataSourceTestResult:
    ok: bool
    message: str
    """One plain sentence: what was reached, or why not (wrong password, table not found, address not allowed)."""
    preview: List[Dict[str, Any]]
    """The first few records as the documents they would become: `external_id`, `name`, `text`, `words`."""
    details: Optional[Dict[str, Any]] = None
    truncated: Optional[bool] = None

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "DataSourceTestResult":
        return cls(ok=data["ok"], message=data["message"], preview=data.get("preview") or [], details=data.get("details"), truncated=data.get("truncated"))


class DataSourcesResource:
    """Data sources: databases, buckets, APIs and websites that feed knowledge on a schedule. Each row, file, record or page
    becomes a document that stays in step with the source. Mirrors /v1/data-sources (see openapi.yaml). Creating, changing,
    testing and syncing need a full-access key.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> List[DataSource]:
        data = self._http.get("/v1/data-sources")
        return [DataSource._from_dict(s) for s in data["data_sources"]]

    def get(self, id: str) -> DataSource:
        return DataSource._from_dict(self._http.get(f"/v1/data-sources/{quote(id)}")["data_source"])

    def create(
        self,
        *,
        provider: str,
        name: str,
        config: Dict[str, Any],
        secret: Optional[Dict[str, Any]] = None,
        collection_ids: Optional[List[str]] = None,
        category: Optional[str] = None,
        indexing: Optional[Dict[str, Any]] = None,
        frequency: Optional[str] = None,
        delete_missing: Optional[bool] = None,
    ) -> DataSource:
        """Saving does not sync: call `sync()`, or set a `frequency`. Raises a 409 `DATA_SOURCE_NAME_TAKEN` error for a name already used.

        `config` is the provider's settings: `postgres`/`mysql` take `host`, `database`, `user`, `ssl`, `table` or a read-only `query`, and
        `id_field`, `title_field`, `content_fields`; `s3` takes `bucket`, `prefix`, `region`, `endpoint`; `rest_api` takes `url`, `auth`,
        `pagination`, `items_path` and the same mapping; `web_crawl` takes `url`, `depth`, `max_pages`; `app` takes `toolkit` (`notion`, `googledrive` or `confluence`), `scope` (Notion title words, a Drive folder id or a Confluence space id) and `max_items`, and reads through the app connected on the Integrations page. `secret` is encrypted at rest and never
        returned: `{"password": ...}`, `{"access_key_id": ..., "secret_access_key": ...}` or `{"value": ...}`.
        """
        body: Dict[str, Any] = {"provider": provider, "name": name, "config": config}
        if secret is not None:
            body["secret"] = secret
        if collection_ids is not None:
            body["collection_ids"] = collection_ids
        if category is not None:
            body["category"] = category
        if indexing is not None:
            body["indexing"] = indexing
        if frequency is not None:
            body["frequency"] = frequency
        if delete_missing is not None:
            body["delete_missing"] = delete_missing
        return DataSource._from_dict(self._http.post("/v1/data-sources", body)["data_source"])

    def update(
        self,
        id: str,
        *,
        name: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        secret: Optional[Dict[str, Any]] = None,
        collection_ids: Optional[List[str]] = None,
        category: Optional[str] = None,
        indexing: Any = None,
        clear_indexing: bool = False,
        frequency: Optional[str] = None,
        delete_missing: Optional[bool] = None,
    ) -> DataSource:
        """`config` is merged over the saved settings. Leave `secret` out to keep the saved credentials. Pass `clear_indexing=True` to go back to
        the default split. The documents the source already made follow a change of `collection_ids`.
        """
        body: Dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if config is not None:
            body["config"] = config
        if secret is not None:
            body["secret"] = secret
        if collection_ids is not None:
            body["collection_ids"] = collection_ids
        if category is not None:
            body["category"] = category
        if clear_indexing:
            body["indexing"] = None
        elif indexing is not None:
            body["indexing"] = indexing
        if frequency is not None:
            body["frequency"] = frequency
        if delete_missing is not None:
            body["delete_missing"] = delete_missing
        return DataSource._from_dict(self._http.patch(f"/v1/data-sources/{quote(id)}", body)["data_source"])

    def delete(self, id: str, *, delete_documents: bool = False) -> Dict[str, Any]:
        """By default its documents are kept as ordinary documents; `delete_documents=True` deletes them too. Raises 409
        `SYNC_IN_PROGRESS` while it syncs. Returns `{"id", "documents_deleted", "documents_kept"}`.
        """
        flag = "true" if delete_documents else "false"
        return cast(Dict[str, Any], self._http.delete(f"/v1/data-sources/{quote(id)}?delete_documents={flag}"))

    def test(
        self,
        *,
        provider: str,
        config: Dict[str, Any],
        secret: Optional[Dict[str, Any]] = None,
        data_source_id: Optional[str] = None,
        sample: Optional[int] = None,
    ) -> DataSourceTestResult:
        """Connect, read a few records and return the documents they would become, before anything is saved. A connection that fails
        returns `ok=False` with a message that says why; it does not raise. `data_source_id` reuses a saved source's credentials.
        """
        body: Dict[str, Any] = {"provider": provider, "config": config}
        if secret is not None:
            body["secret"] = secret
        if data_source_id is not None:
            body["data_source_id"] = data_source_id
        if sample is not None:
            body["sample"] = sample
        return DataSourceTestResult._from_dict(cast(Dict[str, Any], self._http.post("/v1/data-sources/test", body)))

    def sync(self, id: str) -> Dict[str, Any]:
        """Starts a sync and returns at once; follow it in `runs()`. Raises 409 `SYNC_IN_PROGRESS` when it is already syncing."""
        return cast(Dict[str, Any], self._http.post(f"/v1/data-sources/{quote(id)}/sync", {}))

    def runs(self, id: str, *, limit: Optional[int] = None) -> List[DataSourceRun]:
        """The source's sync history, newest first (up to 50)."""
        qs = f"?limit={limit}" if limit is not None else ""
        data = self._http.get(f"/v1/data-sources/{quote(id)}/runs{qs}")
        return [DataSourceRun._from_dict(r) for r in data["runs"]]
