import json

import httpx
import pytest
import respx

from liyaengine import LiyaEngine, LiyaEngineAPIError

BASE_URL = "https://api.test.liyaengine.ai"

TEMPLATE = {
    "id": "healthcare-member", "industry": "healthcare", "audience": "customer", "name": "Healthcare · member facing",
    "description": "For assistants that talk to members and patients.",
    "settings": [{"id": "pii_mode", "label": "PII mode", "value": "Redact"}],
    "topics": ["diagnose my symptoms"], "reply_hint": "Call your doctor.", "workspace_settings": ["redact_healthcare_identifiers"],
}
PREVIEW = {
    "template_id": "healthcare-member",
    "config": {"pre_llm": {"content_policy": {"injection_mode": "balanced", "blocked_topics": ["diagnose my symptoms"]}}},
    "changes": [{"id": "injection_mode", "label": "How injection is judged", "from": "Standard", "to": "Balanced"}],
    "already_set": 3, "topics_added": ["diagnose my symptoms"], "topics_already_blocked": [],
}


@pytest.fixture
def client():
    with LiyaEngine(api_key="liya_test_key", base_url=BASE_URL, max_retries=0) as c:
        yield c


@respx.mock
def test_list_returns_templates(client):
    respx.get(f"{BASE_URL}/v1/guardrail-templates").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"templates": [TEMPLATE]}})
    )
    templates = client.guardrail_templates.list()
    assert templates[0].id == "healthcare-member"
    assert templates[0].workspace_settings == ["redact_healthcare_identifiers"]
    assert templates[0].topics == ["diagnose my symptoms"]


@respx.mock
def test_preview_against_defaults_sends_an_empty_config_and_returns_a_config_for_create(client):
    route = respx.post(f"{BASE_URL}/v1/guardrail-templates/healthcare-member/preview").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"preview": PREVIEW}})
    )
    preview = client.guardrail_templates.preview("healthcare-member")
    assert json.loads(route.calls[0].request.content) == {"config": {}}
    assert preview.changes[0]["to"] == "Balanced"
    assert preview.config["pre_llm"]["content_policy"]["injection_mode"] == "balanced"
    assert preview.already_set == 3


@respx.mock
def test_preview_against_a_policy_config(client):
    route = respx.post(f"{BASE_URL}/v1/guardrail-templates/healthcare-member/preview").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"preview": PREVIEW}})
    )
    client.guardrail_templates.preview("healthcare-member", config={"pre_llm": {"input_fields": {"scan": False}}})
    assert json.loads(route.calls[0].request.content) == {"config": {"pre_llm": {"input_fields": {"scan": False}}}}


@respx.mock
def test_unknown_template_raises_the_api_error(client):
    respx.post(f"{BASE_URL}/v1/guardrail-templates/ghost/preview").mock(
        return_value=httpx.Response(404, json={"success": False, "error": {"code": "TEMPLATE_NOT_FOUND", "message": "There is no guardrail template with that id."}})
    )
    with pytest.raises(LiyaEngineAPIError) as err:
        client.guardrail_templates.preview("ghost")
    assert err.value.status == 404 and err.value.code == "TEMPLATE_NOT_FOUND"
