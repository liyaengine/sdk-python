import json

import httpx
import pytest
import respx

from liyaengine import LiyaEngine, LiyaEngineAPIError

BASE_URL = "https://api.test.liyaengine.ai"
VERDICT = {"passed": True, "action": "allow", "categories": [], "degraded": False, "latency_ms": 3, "issues": []}
USAGE = {"items": 1, "characters": 5, "model_calls": 0, "cost_usd": 0}


def ok(data, status=200):
    return httpx.Response(status, json={"success": True, "data": data})


@pytest.fixture
def client():
    with LiyaEngine(api_key="liya_test_key", base_url=BASE_URL) as c:
        yield c


@respx.mock
def test_check_one_text(client):
    route = respx.post(f"{BASE_URL}/v1/guardrails/check").mock(return_value=ok({**VERDICT, "usage": USAGE}))
    r = client.guardrails.check(stage="pre_llm", content="hello")
    assert r.action == "allow" and r.verdict.degraded is False and r.usage.model_calls == 0
    assert json.loads(route.calls[0].request.content) == {"stage": "pre_llm", "content": "hello"}


@respx.mock
def test_check_many_returns_verdicts_in_order(client):
    route = respx.post(f"{BASE_URL}/v1/guardrails/check").mock(
        return_value=ok({"results": [VERDICT, {**VERDICT, "action": "block", "passed": False, "reply": "No."}], "usage": {**USAGE, "items": 2}})
    )
    r = client.guardrails.check_many(stage="post_llm", items=["a", "b"], system_prompt="secret")
    assert [v.action for v in r.results] == ["allow", "block"] and r.results[1].reply == "No." and r.usage.items == 2
    assert json.loads(route.calls[0].request.content)["system_prompt"] == "secret"


@respx.mock
def test_check_too_large_raises(client):
    respx.post(f"{BASE_URL}/v1/guardrails/check").mock(
        return_value=httpx.Response(413, json={"success": False, "error": {"code": "CONTENT_TOO_LARGE", "message": "Too large."}})
    )
    with pytest.raises(LiyaEngineAPIError) as e:
        client.guardrails.check(stage="pre_llm", content="x")
    assert e.value.code == "CONTENT_TOO_LARGE"


@respx.mock
def test_testing_methods(client):
    respx.get(f"{BASE_URL}/v1/guardrail-policies/p1/tests").mock(return_value=ok({"policy": {"id": "p1"}, "suites": []}))
    draft = respx.post(f"{BASE_URL}/v1/guardrail-policies/p1/draft-run").mock(return_value=ok({"newly_failing": 1}))
    respx.post(f"{BASE_URL}/v1/guardrail-policies/p1/impact").mock(return_value=ok({"changed": 3}))
    mark = respx.post(f"{BASE_URL}/v1/guardrail-policies/p1/impact/mark").mock(return_value=ok({"added": 1}))
    up = respx.post(f"{BASE_URL}/v1/guardrail-policies/p1/upgrade-defaults").mock(return_value=ok({"changes": ["x"], "applied": False}))
    g = client.guardrail_policies
    assert g.tests("p1")["policy"]["id"] == "p1"
    assert g.draft_run("p1", config={"pre_llm": {}})["newly_failing"] == 1
    assert json.loads(draft.calls[0].request.content) == {"config": {"pre_llm": {}}}
    assert g.impact("p1", days=7)["changed"] == 3
    assert g.mark_impact("p1", [{"message_id": "m1", "verdict": "wrong"}])["added"] == 1
    assert json.loads(mark.calls[0].request.content) == {"marks": [{"message_id": "m1", "verdict": "wrong"}]}
    assert g.upgrade_defaults("p1")["applied"] is False
    assert json.loads(up.calls[0].request.content) == {"apply": False}


@respx.mock
def test_gate_and_starter_packs(client):
    respx.get(f"{BASE_URL}/v1/guardrail-policies/gate").mock(return_value=ok({"gate": {"enabled": False, "scope": "critical", "weakening": "confirm"}}))
    put = respx.put(f"{BASE_URL}/v1/guardrail-policies/gate").mock(return_value=ok({"gate": {"enabled": True, "scope": "critical", "weakening": "owner"}}))
    respx.get(f"{BASE_URL}/v1/guardrail-policies/starter-packs").mock(return_value=ok({"packs": [{"id": "floor"}]}))
    imp = respx.post(f"{BASE_URL}/v1/guardrail-policies/starter-packs/floor/import").mock(return_value=ok({"dataset": {"id": "d"}, "suite": {"id": "s"}}))
    g = client.guardrail_policies
    assert g.gate.get()["weakening"] == "confirm"
    assert g.gate.set(enabled=True, weakening="owner")["enabled"] is True
    assert json.loads(put.calls[0].request.content) == {"enabled": True, "weakening": "owner"}
    assert g.starter_packs.list()[0]["id"] == "floor"
    assert g.starter_packs.import_pack("floor", policy_id="p1")["suite"]["id"] == "s"
    assert json.loads(imp.calls[0].request.content) == {"policyId": "p1"}


@respx.mock
def test_update_sends_weakening_acknowledgement(client):
    route = respx.patch(f"{BASE_URL}/v1/guardrail-policies/p1").mock(
        return_value=ok({"policy": {"id": "p1", "name": "P", "description": None, "is_default": True, "is_active": True, "config": {}, "created_at": "a", "updated_at": "b"}})
    )
    client.guardrail_policies.update("p1", config={}, acknowledge_weakening=True, weakening_reason="Approved by legal")
    assert json.loads(route.calls[0].request.content) == {"config": {}, "acknowledge_weakening": True, "weakening_reason": "Approved by legal"}


@respx.mock
def test_suite_that_targets_a_policy(client):
    route = respx.post(f"{BASE_URL}/v1/evals/suites").mock(return_value=ok({"suite": {"id": "su", "tenant_id": "t", "name": "n", "dataset_id": "d", "target_type": "guardrail_policy"}}, 201))
    try:
        client.evaluations.suites.create(name="n", dataset_id="d", policy_id="p1")
    except KeyError:
        pass  # the fixture suite is deliberately minimal; the request is what matters
    assert json.loads(route.calls[0].request.content) == {"name": "n", "dataset_id": "d", "target_type": "guardrail_policy", "policy_id": "p1"}
    with pytest.raises(ValueError):
        client.evaluations.suites.create(name="n", dataset_id="d", policy_id="p1", agent_id="a")
