import json

import httpx
import pytest
import respx

from liyaengine import LiyaEngine, LiyaEngineAPIError

BASE_URL = "https://api.test.liyaengine.ai"
STATS = {"count": 6, "avg_words": 190, "min_words": 120, "max_words": 200}
DOC = {"id": "d1", "name": "a.txt", "category": "document", "chunks": 3, "sizeKb": 1, "embeddingModel": "text-embedding-3-small", "uploadedAt": "2026-01-01", "collections": [],
       "indexing": {"strategy": "fixed", "chunk_size": 500, "source": "upload", "description": "500-word passages"}}


@pytest.fixture
def client():
    with LiyaEngine(api_key="liya_test_key", base_url=BASE_URL, max_retries=0) as c:
        yield c


def ok(data, status=200):
    return httpx.Response(status, json={"success": True, "data": data})


@respx.mock
def test_upload_with_a_chosen_split_reports_how_it_was_split(client):
    route = respx.post(f"{BASE_URL}/v1/documents").mock(return_value=ok(DOC, 201))
    doc = client.documents.upload(file_base64="aGk=", file_name="a.txt", indexing={"strategy": "fixed", "chunk_size": 500})
    assert json.loads(route.calls[0].request.content)["indexing"] == {"strategy": "fixed", "chunk_size": 500}
    assert doc.indexing is not None and doc.indexing.source == "upload" and doc.indexing.chunk_size == 500


@respx.mock
def test_a_document_indexed_before_this_was_recorded_has_no_indexing(client):
    respx.get(f"{BASE_URL}/v1/documents/d1").mock(return_value=ok({**DOC, "indexing": None, "chunkList": []}))
    assert client.documents.get("d1").indexing is None


@respx.mock
def test_indexing_goes_on_file_and_url_jobs(client):
    f = respx.post(f"{BASE_URL}/v1/documents/jobs/file").mock(return_value=ok({"jobId": "j1", "status": "pending"}, 202))
    u = respx.post(f"{BASE_URL}/v1/documents/jobs/url").mock(return_value=ok({"jobId": "j2", "status": "pending"}, 202))
    client.documents.jobs.create_file_job(file_base64="aGk=", file_name="a.txt", indexing={"strategy": "semantic"})
    client.documents.jobs.create_url_job(url="https://a.com", indexing={"strategy": "sliding_window", "chunk_size": 300, "chunk_overlap": 50})
    assert json.loads(f.calls[0].request.content)["indexing"] == {"strategy": "semantic"}
    assert json.loads(u.calls[0].request.content)["indexing"] == {"strategy": "sliding_window", "chunk_size": 300, "chunk_overlap": 50}


@respx.mock
def test_preview_an_indexed_document_against_how_it_is_split_now(client):
    route = respx.post(f"{BASE_URL}/v1/documents/indexing/preview").mock(return_value=ok({
        "options": {"strategy": "fixed", "chunk_size": 200}, "description": "200-word passages", "stats": STATS,
        "samples": [{"index": 0, "words": 200, "text": "First"}], "current": {"stats": {**STATS, "count": 3}, "description": "500-word passages"},
        "approximate": False, "uses_embeddings": False,
    }))
    p = client.documents.preview_indexing(document_id="d1", indexing={"strategy": "fixed", "chunk_size": 200})
    assert json.loads(route.calls[0].request.content) == {"indexing": {"strategy": "fixed", "chunk_size": 200}, "document_id": "d1"}
    assert p.stats["count"] == 6 and p.current is not None and p.current["stats"]["count"] == 3 and p.approximate is False


@respx.mock
def test_preview_a_file_defaults_to_the_built_in_splitter(client):
    route = respx.post(f"{BASE_URL}/v1/documents/indexing/preview").mock(return_value=ok({"options": {}, "description": "Built-in", "stats": STATS, "samples": [], "uses_embeddings": False}))
    client.documents.preview_indexing(file_base64="aGk=", file_name="a.txt")
    assert json.loads(route.calls[0].request.content) == {"indexing": {}, "file_base64": "aGk=", "file_name": "a.txt"}


@respx.mock
def test_reindex_asks_for_confirmation_before_replacing_corrected_passages(client):
    route = respx.post(f"{BASE_URL}/v1/documents/d1/reindex")
    route.mock(return_value=httpx.Response(409, json={"success": False, "error": {"code": "EDITS_WOULD_BE_REPLACED", "message": "2 passages have been corrected."}}))
    with pytest.raises(LiyaEngineAPIError) as e:
        client.documents.reindex("d1", indexing={"strategy": "fixed", "chunk_size": 200})
    assert e.value.status == 409 and e.value.code == "EDITS_WOULD_BE_REPLACED"
    route.mock(return_value=ok({"id": "d1", "chunks": 6, "previous_chunks": 3, "approximate": False,
                                "indexing": {"strategy": "fixed", "chunk_size": 200, "source": "upload", "description": "200-word passages"}}))
    r = client.documents.reindex("d1", indexing={"strategy": "fixed", "chunk_size": 200}, confirm_replace_edits=True)
    assert json.loads(route.calls[1].request.content)["confirm_replace_edits"] is True
    assert r.previous_chunks == 3 and r.chunks == 6 and r.indexing.description == "200-word passages"


@respx.mock
def test_reindex_surfaces_not_reindexable(client):
    respx.post(f"{BASE_URL}/v1/documents/crawled/reindex").mock(return_value=httpx.Response(409, json={"success": False, "error": {"code": "NOT_REINDEXABLE", "message": "website"}}))
    with pytest.raises(LiyaEngineAPIError) as e:
        client.documents.reindex("crawled", indexing={})
    assert e.value.code == "NOT_REINDEXABLE"
