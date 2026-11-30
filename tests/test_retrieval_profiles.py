import json

import httpx
import pytest
import respx

from liyaengine import LiyaEngine, LiyaEngineAPIError

BASE_URL = "https://api.test.liyaengine.ai"

CONFIG = {"search_mode": "hybrid", "top_k": 4, "min_similarity": 0.8, "semantic_weight": 0.45, "fusion_algorithm": "rrf", "rerank": True}
PROFILE = {"id": "p1", "name": "Policy answers", "description": None, "config": CONFIG, "is_default": False, "collection_count": 2, "created_at": "2026-01-01", "updated_at": "2026-01-01"}


@pytest.fixture
def client():
    with LiyaEngine(api_key="liya_test_key", base_url=BASE_URL, max_retries=0) as c:
        yield c


def ok(data, status=200):
    return httpx.Response(status, json={"success": True, "data": data})


@respx.mock
def test_lists_and_gets_profiles(client):
    respx.get(f"{BASE_URL}/v1/retrieval-profiles").mock(return_value=ok({"profiles": [PROFILE]}))
    respx.get(f"{BASE_URL}/v1/retrieval-profiles/p1").mock(return_value=ok({"profile": PROFILE}))
    assert client.retrieval_profiles.list()[0].config.top_k == 4
    p = client.retrieval_profiles.get("p1")
    assert p.name == "Policy answers" and p.collection_count == 2 and p.config.rerank is True


@respx.mock
def test_creates_with_only_the_settings_passed_and_surfaces_a_duplicate_name(client):
    route = respx.post(f"{BASE_URL}/v1/retrieval-profiles").mock(return_value=ok({"profile": PROFILE}, 201))
    client.retrieval_profiles.create(name="Policy answers", config={"top_k": 4}, is_default=False)
    assert json.loads(route.calls[0].request.content) == {"name": "Policy answers", "config": {"top_k": 4}, "is_default": False}
    route.mock(return_value=httpx.Response(409, json={"success": False, "error": {"code": "PROFILE_NAME_TAKEN", "message": "taken"}}))
    with pytest.raises(LiyaEngineAPIError) as e:
        client.retrieval_profiles.create(name="dup")
    assert e.value.status == 409 and e.value.code == "PROFILE_NAME_TAKEN"


@respx.mock
def test_update_clears_a_description_with_none_and_keeps_it_when_left_out(client):
    route = respx.patch(f"{BASE_URL}/v1/retrieval-profiles/p1").mock(return_value=ok({"profile": PROFILE}))
    client.retrieval_profiles.update("p1", description=None, is_default=True)
    assert json.loads(route.calls[0].request.content) == {"description": None, "is_default": True}
    client.retrieval_profiles.update("p1", name="Renamed")
    assert json.loads(route.calls[1].request.content) == {"name": "Renamed"}


@respx.mock
def test_delete_reports_how_many_collections_fell_back(client):
    respx.delete(f"{BASE_URL}/v1/retrieval-profiles/p1").mock(return_value=ok({"id": "p1", "collections_reset": 2}))
    assert client.retrieval_profiles.delete("p1") == {"id": "p1", "collections_reset": 2}


@respx.mock
def test_preview_explains_each_passage(client):
    route = respx.post(f"{BASE_URL}/v1/retrieval-profiles/preview").mock(return_value=ok({
        "applied": {"config": CONFIG, "source": "draft", "profile": None},
        "results": [{"rank": 1, "content": "Refunds within 30 days", "similarity": 0.9, "meaning_score": None, "keyword_score": 3.0, "rerank_score": 0.8,
                     "found_by": ["keywords"], "document": {"id": "d1", "name": "Refunds", "category": "policy"}, "collections": [{"slug": "h", "label": "Handbook"}]}],
        "metrics": {"latency_ms": 90, "returned": 1, "reranked": True},
    }))
    out = client.retrieval_profiles.preview(query="refund window", config={"top_k": 3})
    assert json.loads(route.calls[0].request.content) == {"query": "refund window", "config": {"top_k": 3}}
    assert out.applied_source == "draft" and out.applied_config.top_k == 4
    assert out.results[0].meaning_score is None and out.results[0].found_by == ["keywords"]
    assert out.metrics["reranked"] is True


@respx.mock
def test_collections_query_takes_a_profile_and_reports_what_ran(client):
    route = respx.post(f"{BASE_URL}/v1/collections/query").mock(return_value=ok({"results": [], "total": 0, "retrieval": {"profile": {"id": "p1", "name": "Policy answers"}, "source": "request"}}))
    out = client.collections.query(query="q", profile_id="p1")
    assert json.loads(route.calls[0].request.content) == {"query": "q", "profile_id": "p1"}
    assert out.retrieval == {"profile": {"id": "p1", "name": "Policy answers"}, "source": "request"}


@respx.mock
def test_collections_update_sets_and_clears_the_profile(client):
    coll = {"id": "c1", "slug": "h", "label": "H", "color": "#000", "created_at": "x", "retrieval_profile_id": "p1"}
    route = respx.patch(f"{BASE_URL}/v1/collections/c1").mock(return_value=ok({"collection": coll}))
    assert client.collections.update("c1", retrieval_profile_id="p1").retrieval_profile_id == "p1"
    assert json.loads(route.calls[0].request.content) == {"retrieval_profile_id": "p1"}
    client.collections.update("c1", retrieval_profile_id=None)
    assert json.loads(route.calls[1].request.content) == {"retrieval_profile_id": None}
    client.collections.update("c1", label="New")
    assert json.loads(route.calls[2].request.content) == {"label": "New"}
