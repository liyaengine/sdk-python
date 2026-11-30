from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, cast
from urllib.parse import quote

from .._http import HttpClient

# Distinguishes "not given" from an explicit None (None clears a collection's retrieval profile).
_UNSET: Any = object()


@dataclass(frozen=True)
class Collection:
    id: str
    slug: str
    label: str
    color: str
    created_at: str
    domain_keys: List[str]
    tags: List[str]
    visibility: str
    last_synced_at: Optional[str]
    retrieval_config: Optional[Dict[str, Any]]
    default_embedding_model: Optional[str]
    default_chunking_strategy: Optional[str]
    default_chunk_size: Optional[int]
    default_chunk_overlap: Optional[int]
    retrieval_profile_id: Optional[str] = None
    """The retrieval profile this collection searches with. None uses the workspace default, then the built-in settings."""

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "Collection":
        return cls(
            id=data["id"],
            slug=data["slug"],
            label=data["label"],
            color=data["color"],
            created_at=data["created_at"],
            domain_keys=data.get("domain_keys", []),
            tags=data.get("tags", []),
            visibility=data.get("visibility", "workspace"),
            last_synced_at=data.get("last_synced_at"),
            retrieval_config=data.get("retrieval_config"),
            default_embedding_model=data.get("default_embedding_model"),
            default_chunking_strategy=data.get("default_chunking_strategy"),
            default_chunk_size=data.get("default_chunk_size"),
            default_chunk_overlap=data.get("default_chunk_overlap"),
            retrieval_profile_id=data.get("retrieval_profile_id"),
        )


@dataclass(frozen=True)
class KnowledgeChunk:
    source_type: str
    content_text: str
    metadata: Dict[str, Any]
    similarity: float
    """Cosine similarity, 0-1. min_similarity is applied as a hard filter server-side (default 0.5) — every result returned already cleared that bar."""
    source_id: Optional[str] = None

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "KnowledgeChunk":
        return cls(
            source_type=data["source_type"],
            source_id=data.get("source_id"),
            content_text=data["content_text"],
            metadata=data.get("metadata", {}),
            similarity=data["similarity"],
        )


class CollectionDomainsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def attach(self, collection_id: str, domain_key: str) -> None:
        self._http.post(f"/v1/collections/{quote(collection_id)}/domains/{quote(domain_key)}")

    def detach(self, collection_id: str, domain_key: str) -> None:
        """Detach only — never deletes the collection, even if this was its last attachment. Idempotent."""
        self._http.delete(f"/v1/collections/{quote(collection_id)}/domains/{quote(domain_key)}")


@dataclass(frozen=True)
class CollectionDocumentSummary:
    """The shape GET /v1/collections/{id}/documents actually returns — a
    real, pre-existing backend asymmetry, not the full Document type. No
    category, uploaded_by, or collections field; confirmed against
    collectionAttachmentService.ts's listCollectionDocuments().
    """

    id: str
    name: str
    chunks: int
    size_kb: int
    embedding_model: Optional[str]
    uploaded_at: str

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "CollectionDocumentSummary":
        return cls(
            id=data["id"],
            name=data["name"],
            chunks=data["chunks"],
            size_kb=data["sizeKb"],
            embedding_model=data.get("embeddingModel"),
            uploaded_at=data["uploadedAt"],
        )


class CollectionDocumentsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self, collection_id: str) -> List[CollectionDocumentSummary]:
        data = self._http.get(f"/v1/collections/{quote(collection_id)}/documents")
        return [CollectionDocumentSummary._from_dict(d) for d in data["documents"]]

    def attach(self, collection_id: str, document_id: str) -> None:
        """Reference only — a collection never owns/copies a document; embeddings are never touched."""
        self._http.post(f"/v1/collections/{quote(collection_id)}/documents/{quote(document_id)}")

    def detach(self, collection_id: str, document_id: str) -> None:
        """Detach only; the document itself and its embeddings are untouched. Idempotent."""
        self._http.delete(f"/v1/collections/{quote(collection_id)}/documents/{quote(document_id)}")


class CollectionsResource:
    """Tenant-wide knowledge collections — organize documents, scope
    retrieval, attach to one or many domains. Mirrors GET/POST
    /v1/collections and GET/PATCH/DELETE /v1/collections/{id} exactly
    (see liyaengine-api's openapi.yaml).
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http
        self.domains = CollectionDomainsResource(http)
        self.documents = CollectionDocumentsResource(http)

    def list(self) -> List[Collection]:
        data = self._http.get("/v1/collections")
        return [Collection._from_dict(c) for c in data["collections"]]

    def get(self, id: str) -> Collection:
        data = self._http.get(f"/v1/collections/{id}")
        return Collection._from_dict(data["collection"])

    def create(
        self,
        *,
        slug: str,
        label: str,
        domain_keys: Optional[List[str]] = None,
        color: Optional[str] = None,
        default_embedding_model: Optional[str] = None,
        default_chunking_strategy: Optional[str] = None,
        default_chunk_size: Optional[int] = None,
        default_chunk_overlap: Optional[int] = None,
    ) -> Collection:
        """domain_keys omitted or empty creates a "general" collection — not
        owned by any domain, queryable tenant-wide via query() rather than
        attached to a specific domain's retrieval. Still attachable to
        specific domains afterward via .domains.attach().
        """
        body: Dict[str, Any] = {"slug": slug, "label": label, "domain_keys": domain_keys or []}
        if color is not None:
            body["color"] = color
        if default_embedding_model is not None:
            body["default_embedding_model"] = default_embedding_model
        if default_chunking_strategy is not None:
            body["default_chunking_strategy"] = default_chunking_strategy
        if default_chunk_size is not None:
            body["default_chunk_size"] = default_chunk_size
        if default_chunk_overlap is not None:
            body["default_chunk_overlap"] = default_chunk_overlap

        data = self._http.post("/v1/collections", body)
        return Collection._from_dict(data["collection"])

    def update(
        self,
        id: str,
        *,
        label: Optional[str] = None,
        color: Optional[str] = None,
        tags: Optional[List[str]] = None,
        visibility: Optional[str] = None,
        retrieval_config: Optional[Dict[str, Any]] = None,
        retrieval_profile_id: Any = _UNSET,
        default_embedding_model: Optional[str] = None,
        default_chunking_strategy: Optional[str] = None,
        default_chunk_size: Optional[int] = None,
        default_chunk_overlap: Optional[int] = None,
    ) -> Collection:
        """`retrieval_profile_id` sets the retrieval profile this collection searches with; pass None to clear it."""
        body: Dict[str, Any] = {}
        if retrieval_profile_id is not _UNSET:
            body["retrieval_profile_id"] = retrieval_profile_id
        if label is not None:
            body["label"] = label
        if color is not None:
            body["color"] = color
        if tags is not None:
            body["tags"] = tags
        if visibility is not None:
            body["visibility"] = visibility
        if retrieval_config is not None:
            body["retrieval_config"] = retrieval_config
        if default_embedding_model is not None:
            body["default_embedding_model"] = default_embedding_model
        if default_chunking_strategy is not None:
            body["default_chunking_strategy"] = default_chunking_strategy
        if default_chunk_size is not None:
            body["default_chunk_size"] = default_chunk_size
        if default_chunk_overlap is not None:
            body["default_chunk_overlap"] = default_chunk_overlap

        data = self._http.patch(f"/v1/collections/{id}", body)
        return Collection._from_dict(data["collection"])

    def delete(self, id: str) -> None:
        self._http.delete(f"/v1/collections/{id}")

    def analytics(self, id: str) -> Dict[str, Any]:
        """On-the-fly aggregation — no dedicated rollup table, so this reflects live state exactly."""
        return cast(Dict[str, Any], self._http.get(f"/v1/collections/{quote(id)}/analytics"))

    def connections(self, id: str) -> Dict[str, Any]:
        """What references this collection — domains, intents, agents (indirect
        via domain), and workflows (always None — no workflow-to-collection
        link, direct or indirect, exists in the schema; a real answer, not a stub).
        """
        return cast(Dict[str, Any], self._http.get(f"/v1/collections/{quote(id)}/connections"))

    def query(
        self,
        *,
        query: str,
        collection_ids: Optional[List[str]] = None,
        top_k: Optional[int] = None,
        profile_id: Optional[str] = None,
        access: Optional[Dict[str, Any]] = None,
    ) -> "QueryCollectionsResult":
        """Direct retrieval — no Domain, Intent, or Agent involved at all.
        Pass collection_ids to search specific collections, or omit it to
        search every general collection the tenant owns. Subject to the
        account's monthly KBaaS query quota, same as a domain's own query().

        `profile_id` searches with a saved retrieval profile; omit it to use the collection's own profile, then the
        workspace default, then the built-in settings. A `top_k` sent here wins over the profile's. The result's
        `retrieval` says which settings ran.

        `access={"groups": [...]}` restricts results to what that end user may see
        (unrestricted documents plus those sharing a group). Omit it for no
        restriction; `{"groups": []}` means unrestricted documents only.
        """
        body: Dict[str, Any] = {"query": query}
        if collection_ids is not None:
            body["collection_ids"] = collection_ids
        if top_k is not None:
            body["top_k"] = top_k
        if profile_id is not None:
            body["profile_id"] = profile_id
        if access is not None:
            body["access"] = access
        data = self._http.post("/v1/collections/query", body)
        return QueryCollectionsResult._from_dict(cast(Dict[str, Any], data))


@dataclass(frozen=True)
class QueryCollectionsResult:
    results: List[KnowledgeChunk]
    total: int
    retrieval: Optional[Dict[str, Any]] = None
    """Which settings the search ran with: `{"profile": {"id", "name"} | None, "source": "request" | "collection" | "workspace_default" | "built_in"}`."""

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "QueryCollectionsResult":
        return cls(
            results=[KnowledgeChunk._from_dict(r) for r in data.get("results", [])],
            total=data["total"],
            retrieval=data.get("retrieval"),
        )
