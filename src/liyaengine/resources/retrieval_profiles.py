from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, cast
from urllib.parse import quote

from .._http import HttpClient

# Distinguishes "not given" from an explicit None (None clears a description).
_UNSET: Any = object()


@dataclass(frozen=True)
class RetrievalProfileConfig:
    """The search settings a profile holds. Every field is applied by the search."""

    search_mode: str
    """`hybrid` combines meaning (vectors) with exact words (keywords); `semantic` uses meaning only."""
    top_k: int
    """How many passages come back, 1 to 20."""
    min_similarity: float
    """0 to 1. Meaning matches below this are dropped. In hybrid mode a passage that contains the exact words in the query is kept regardless."""
    semantic_weight: float
    """Hybrid only, 0 to 1. The share of the ranking given to meaning; the rest goes to exact keywords."""
    fusion_algorithm: str
    """Hybrid only. `rrf` or `weighted_average`."""
    rerank: bool
    """Re-order the shortlist with a second relevance pass."""

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "RetrievalProfileConfig":
        return cls(
            search_mode=data["search_mode"],
            top_k=data["top_k"],
            min_similarity=data["min_similarity"],
            semantic_weight=data["semantic_weight"],
            fusion_algorithm=data["fusion_algorithm"],
            rerank=data["rerank"],
        )


@dataclass(frozen=True)
class RetrievalProfile:
    id: str
    name: str
    description: Optional[str]
    config: RetrievalProfileConfig
    is_default: bool
    """Collections with no profile of their own search with the default. Only one profile is the default."""
    collection_count: int
    created_at: str
    updated_at: str

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "RetrievalProfile":
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description"),
            config=RetrievalProfileConfig._from_dict(data["config"]),
            is_default=data.get("is_default", False),
            collection_count=data.get("collection_count", 0),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
        )


@dataclass(frozen=True)
class RetrievalPreviewResult:
    rank: int
    content: str
    similarity: float
    meaning_score: Optional[float]
    """How close the passage is in meaning; None when only the exact keywords found it."""
    keyword_score: Optional[float]
    rerank_score: Optional[float]
    found_by: List[str]
    """`meaning`, `keywords`, or both."""
    document: Optional[Dict[str, Any]]
    collections: List[Dict[str, Any]]

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "RetrievalPreviewResult":
        return cls(
            rank=data["rank"],
            content=data["content"],
            similarity=data["similarity"],
            meaning_score=data.get("meaning_score"),
            keyword_score=data.get("keyword_score"),
            rerank_score=data.get("rerank_score"),
            found_by=data.get("found_by", []),
            document=data.get("document"),
            collections=data.get("collections", []),
        )


@dataclass(frozen=True)
class RetrievalPreview:
    applied_config: RetrievalProfileConfig
    applied_source: str
    """`request`, `draft`, `collection`, `workspace_default` or `built_in`."""
    applied_profile: Optional[Dict[str, Any]]
    results: List[RetrievalPreviewResult]
    metrics: Dict[str, Any]

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "RetrievalPreview":
        applied = data["applied"]
        return cls(
            applied_config=RetrievalProfileConfig._from_dict(applied["config"]),
            applied_source=applied["source"],
            applied_profile=applied.get("profile"),
            results=[RetrievalPreviewResult._from_dict(r) for r in data.get("results", [])],
            metrics=data.get("metrics", {}),
        )


class RetrievalProfilesResource:
    """Retrieval profiles: named search settings that collections search with. A search uses the profile
    named on the request, else the one on the collection, else the workspace default, else the built-in
    settings. Mirrors /v1/retrieval-profiles (see openapi.yaml). Creating, changing and deleting need a
    full-access key.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> List[RetrievalProfile]:
        data = self._http.get("/v1/retrieval-profiles")
        return [RetrievalProfile._from_dict(p) for p in data["profiles"]]

    def get(self, id: str) -> RetrievalProfile:
        data = self._http.get(f"/v1/retrieval-profiles/{quote(id)}")
        return RetrievalProfile._from_dict(data["profile"])

    def create(
        self,
        *,
        name: str,
        description: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        is_default: Optional[bool] = None,
    ) -> RetrievalProfile:
        """Settings you leave out of `config` take their defaults. Raises a 409 `PROFILE_NAME_TAKEN`
        error for a name already used in the workspace. `is_default=True` clears the previous default.
        """
        body: Dict[str, Any] = {"name": name}
        if description is not None:
            body["description"] = description
        if config is not None:
            body["config"] = config
        if is_default is not None:
            body["is_default"] = is_default
        data = self._http.post("/v1/retrieval-profiles", body)
        return RetrievalProfile._from_dict(data["profile"])

    def update(
        self,
        id: str,
        *,
        name: Optional[str] = None,
        description: Any = _UNSET,
        config: Optional[Dict[str, Any]] = None,
        is_default: Optional[bool] = None,
    ) -> RetrievalProfile:
        """Pass `description=None` to clear the description; leave it out to keep it."""
        body: Dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if description is not _UNSET:
            body["description"] = description
        if config is not None:
            body["config"] = config
        if is_default is not None:
            body["is_default"] = is_default
        data = self._http.patch(f"/v1/retrieval-profiles/{quote(id)}", body)
        return RetrievalProfile._from_dict(data["profile"])

    def delete(self, id: str) -> Dict[str, Any]:
        """Collections that used the profile fall back to the workspace default, then the built-in
        settings. Returns `{"id": ..., "collections_reset": n}`.
        """
        return cast(Dict[str, Any], self._http.delete(f"/v1/retrieval-profiles/{quote(id)}"))

    def preview(
        self,
        *,
        query: str,
        profile_id: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        collection_ids: Optional[List[str]] = None,
    ) -> RetrievalPreview:
        """Run a query the way a profile would and explain each passage: its meaning, keyword and
        re-rank scores, its document and collections, and what found it. The same search a live query
        runs. Changes nothing and does not count against the knowledge query quota. `config` (unsaved
        settings) wins over `profile_id`; omit `collection_ids` to search every collection. Needs a
        full-access key (it is a POST).
        """
        body: Dict[str, Any] = {"query": query}
        if profile_id is not None:
            body["profile_id"] = profile_id
        if config is not None:
            body["config"] = config
        if collection_ids is not None:
            body["collection_ids"] = collection_ids
        data = self._http.post("/v1/retrieval-profiles/preview", body)
        return RetrievalPreview._from_dict(cast(Dict[str, Any], data))
