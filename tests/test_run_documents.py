import json

import httpx
import pytest
import respx

from liyaengine import (
    KeptDocument, DownloadedDocument, LiyaEngine, LiyaEngineAPIError, attachment_from_bytes, attachment_from_path,
)

BASE_URL = "https://api.test.liyaengine.ai"
ORIGINAL = bytes([0x25, 0x50, 0x44, 0x46, 0x00, 0xFF, 0x10])
PROVENANCE = {
    "file_name": "lab.jpg", "format": "image", "ai_read_pages": [1], "second_read": "checked",
    "warnings": ["Text was transcribed from this image with AI. Spot-check it for accuracy."],
    "document_id": "doc_1", "retained_until": "2026-12-15T10:00:00.000Z",
}


def _client() -> LiyaEngine:
    return LiyaEngine(api_key="liya_test_key", base_url=BASE_URL, max_retries=0)


def test_attachment_from_bytes_encodes_base64():
    import base64
    att = attachment_from_bytes("scan.pdf", ORIGINAL)
    assert att == {"file_name": "scan.pdf", "file_base64": base64.b64encode(ORIGINAL).decode()}
    assert attachment_from_bytes("a.bin", bytearray(ORIGINAL))["file_base64"] == att["file_base64"]


def test_attachment_from_path_reads_the_file_and_uses_its_name(tmp_path):
    f = tmp_path / "lab-report.jpg"
    f.write_bytes(ORIGINAL)
    assert attachment_from_path(f)["file_name"] == "lab-report.jpg"
    assert attachment_from_path(str(f), file_name="renamed.png")["file_name"] == "renamed.png"
    assert attachment_from_path(f)["file_base64"] == attachment_from_bytes("x", ORIGINAL)["file_base64"]


@respx.mock
def test_agent_run_sends_attachments_and_returns_provenance():
    route = respx.post(f"{BASE_URL}/v1/agents/care-assistant/run").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {
            "run_id": "run_1", "session_id": "s1", "status": "completed", "output": "HbA1c is high.", "attachments": [PROVENANCE],
        }})
    )
    att = attachment_from_bytes("lab.jpg", ORIGINAL)
    with _client() as client:
        result = client.agents.run("care-assistant", input={"message": "Explain this", "user_id": "p1", "attachments": [att]})
    assert json.loads(route.calls[0].request.content)["input"]["attachments"] == [att]
    assert result["attachments"][0]["second_read"] == "checked"
    assert result["attachments"][0]["document_id"] == "doc_1"


@respx.mock
def test_documents_refusal_raises_with_its_code():
    respx.post(f"{BASE_URL}/v1/agents/closed/run").mock(
        return_value=httpx.Response(422, json={"success": False, "error": {"code": "DOCUMENTS_NOT_ACCEPTED", "message": "This agent does not accept documents."}})
    )
    with _client() as client, pytest.raises(LiyaEngineAPIError) as err:
        client.agents.run("closed", input={"message": "x", "attachments": [attachment_from_bytes("a.pdf", ORIGINAL)]})
    assert err.value.status == 422 and err.value.code == "DOCUMENTS_NOT_ACCEPTED"


@respx.mock
def test_list_run_documents_returns_kept_documents_without_content():
    respx.get(f"{BASE_URL}/v1/agents/care-assistant/runs/run_1/documents").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"documents": [{
            "id": "doc_1", "file_name": "lab.jpg", "mime_type": "image/jpeg", "size_bytes": 7, "pages": None,
            "ai_read_pages": [1], "provenance": PROVENANCE, "created_at": "2026-12-14T10:00:00.000Z", "expires_at": "2026-12-15T10:00:00.000Z",
        }]}})
    )
    with _client() as client:
        docs = client.agents.list_run_documents("care-assistant", "run_1")
    assert len(docs) == 1 and isinstance(docs[0], KeptDocument)
    assert docs[0].id == "doc_1" and docs[0].size_bytes == 7 and docs[0].mime_type == "image/jpeg"
    assert not hasattr(docs[0], "content")


@respx.mock
def test_download_returns_the_original_byte_for_byte_with_name_and_type():
    route = respx.get(f"{BASE_URL}/v1/agents/care-assistant/runs/run_1/documents/doc_1").mock(
        return_value=httpx.Response(200, content=ORIGINAL, headers={"Content-Type": "image/jpeg", "Content-Disposition": 'attachment; filename="lab.jpg"'})
    )
    with _client() as client:
        doc = client.agents.download_run_document("care-assistant", "run_1", "doc_1")
    assert isinstance(doc, DownloadedDocument)
    assert doc.data == ORIGINAL and doc.file_name == "lab.jpg" and doc.content_type == "image/jpeg"
    assert route.calls[0].request.headers["authorization"] == "Bearer liya_test_key"


@respx.mock
def test_download_of_a_gone_document_raises_the_api_error():
    respx.get(f"{BASE_URL}/v1/agents/care-assistant/runs/run_1/documents/gone").mock(
        return_value=httpx.Response(404, json={"success": False, "error": {"code": "DOCUMENT_NOT_FOUND", "message": "Document 'gone' was not found, or has expired."}})
    )
    with _client() as client, pytest.raises(LiyaEngineAPIError) as err:
        client.agents.download_run_document("care-assistant", "run_1", "gone")
    assert err.value.status == 404 and err.value.code == "DOCUMENT_NOT_FOUND"


@respx.mock
def test_delete_run_document_calls_delete():
    route = respx.delete(f"{BASE_URL}/v1/agents/care-assistant/runs/run_1/documents/doc_1").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"deleted": True}})
    )
    with _client() as client:
        client.agents.delete_run_document("care-assistant", "run_1", "doc_1")
    assert route.called
