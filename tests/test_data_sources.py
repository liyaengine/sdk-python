import json

import httpx
import pytest
import respx

from liyaengine import LiyaEngine, LiyaEngineAPIError

BASE_URL = "https://api.test.liyaengine.ai"
RUN = {"id": "r1", "status": "completed", "trigger": "automatic", "started_at": "2026-11-30T10:00:00Z", "completed_at": "2026-11-30T10:00:42Z",
       "added": 3, "updated": 2, "unchanged": 40, "removed": 1, "failed": 0, "truncated": False, "error_message": None, "problems": []}
SOURCE = {"id": "s1", "name": "Support articles", "provider": "postgres", "status": "synced", "error_message": None, "location": "db.example.com / kb / articles",
          "config": {"host": "db.example.com"}, "has_secret": True, "collection_ids": ["c1"], "category": None, "indexing": None, "frequency": "daily",
          "delete_missing": True, "next_sync_at": None, "last_synced_at": None, "doc_count": 45, "syncing": False, "created_at": "2026-11-01", "last_run": RUN}


@pytest.fixture
def client():
    with LiyaEngine(api_key="liya_test_key", base_url=BASE_URL, max_retries=0) as c:
        yield c


def ok(data, status=200):
    return httpx.Response(status, json={"success": True, "data": data})


@respx.mock
def test_lists_and_gets_sources_and_never_sees_credentials(client):
    respx.get(f"{BASE_URL}/v1/data-sources").mock(return_value=ok({"data_sources": [SOURCE]}))
    respx.get(f"{BASE_URL}/v1/data-sources/s1").mock(return_value=ok({"data_source": SOURCE}))
    all_sources = client.data_sources.list()
    assert all_sources[0].name == "Support articles" and all_sources[0].has_secret is True and all_sources[0].doc_count == 45
    assert "password" not in repr(all_sources).lower()
    got = client.data_sources.get("s1")
    assert got.last_run is not None and got.last_run.added == 3 and got.last_run.truncated is False


@respx.mock
def test_creates_with_credentials_and_surfaces_a_duplicate_name(client):
    route = respx.post(f"{BASE_URL}/v1/data-sources").mock(return_value=ok({"data_source": SOURCE}, 201))
    client.data_sources.create(provider="postgres", name="Support articles", config={"host": "db.example.com", "table": "articles", "id_field": "id"},
                               secret={"password": "pw"}, frequency="daily", collection_ids=["c1"])
    body = json.loads(route.calls[0].request.content)
    assert body["provider"] == "postgres" and body["secret"] == {"password": "pw"} and body["frequency"] == "daily" and body["collection_ids"] == ["c1"]
    route.mock(return_value=httpx.Response(409, json={"success": False, "error": {"code": "DATA_SOURCE_NAME_TAKEN", "message": "taken"}}))
    with pytest.raises(LiyaEngineAPIError) as e:
        client.data_sources.create(provider="web_crawl", name="dup", config={"url": "https://a.com"})
    assert e.value.status == 409 and e.value.code == "DATA_SOURCE_NAME_TAKEN"


@respx.mock
def test_a_failed_connection_test_returns_the_reason_instead_of_raising(client):
    route = respx.post(f"{BASE_URL}/v1/data-sources/test").mock(return_value=ok({"ok": False, "message": "The database rejected the user name or password.", "preview": []}))
    r = client.data_sources.test(provider="postgres", config={"host": "x"}, secret={"password": "bad"}, sample=2)
    assert json.loads(route.calls[0].request.content)["sample"] == 2
    assert r.ok is False and r.message == "The database rejected the user name or password." and r.preview == []


@respx.mock
def test_update_clears_the_split_only_when_asked_and_keeps_credentials_when_left_out(client):
    route = respx.patch(f"{BASE_URL}/v1/data-sources/s1").mock(return_value=ok({"data_source": SOURCE}))
    client.data_sources.update("s1", frequency="weekly", clear_indexing=True)
    assert json.loads(route.calls[0].request.content) == {"indexing": None, "frequency": "weekly"}
    client.data_sources.update("s1", name="Renamed")
    body = json.loads(route.calls[1].request.content)
    assert body == {"name": "Renamed"} and "secret" not in body


@respx.mock
def test_sync_runs_and_delete(client):
    respx.post(f"{BASE_URL}/v1/data-sources/s1/sync").mock(return_value=ok({"started": True}, 202))
    respx.post(f"{BASE_URL}/v1/data-sources/busy/sync").mock(return_value=httpx.Response(409, json={"success": False, "error": {"code": "SYNC_IN_PROGRESS", "message": "already syncing"}}))
    runs = respx.get(f"{BASE_URL}/v1/data-sources/s1/runs").mock(return_value=ok({"runs": [RUN]}))
    delete = respx.delete(f"{BASE_URL}/v1/data-sources/s1").mock(return_value=ok({"id": "s1", "documents_deleted": 0, "documents_kept": 45}))
    assert client.data_sources.sync("s1") == {"started": True}
    with pytest.raises(LiyaEngineAPIError) as e:
        client.data_sources.sync("busy")
    assert e.value.code == "SYNC_IN_PROGRESS"
    r = client.data_sources.runs("s1", limit=5)
    assert "limit=5" in str(runs.calls[0].request.url) and r[0].removed == 1 and r[0].problems == []
    assert client.data_sources.delete("s1")["documents_kept"] == 45
    assert "delete_documents=false" in str(delete.calls[0].request.url)
    client.data_sources.delete("s1", delete_documents=True)
    assert "delete_documents=true" in str(delete.calls[1].request.url)
