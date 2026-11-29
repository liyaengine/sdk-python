import httpx
import pytest
import respx

from liyaengine import LiyaEngine, LiyaEngineAPIError

BASE_URL = "https://api.test.liyaengine.ai"

FIXTURE_DATASET = {
    "id": "ds_123",
    "tenant_id": "tenant_1",
    "name": "Support Replies",
    "description": None,
    "created_at": "2026-01-01T00:00:00.000Z",
    "updated_at": "2026-01-01T00:00:00.000Z",
}

FIXTURE_CASE = {
    "id": "case_123",
    "tenant_id": "tenant_1",
    "dataset_id": "ds_123",
    "input": {"q": "hi"},
    "message": None,
    "expected_output": None,
    "notes": None,
    "created_at": "2026-01-01T00:00:00.000Z",
}

FIXTURE_SUITE = {
    "id": "suite_123",
    "tenant_id": "tenant_1",
    "name": "Refund Suite",
    "domain_key": "support",
    "intent_key": "refund",
    "dataset_id": "ds_123",
    "custom_scorer_expression": None,
    "custom_scorer_label": None,
    "custom_scorer_webhook_url": None,
    "custom_scorer_webhook_secret_set": False,
    "baseline_run_id": None,
    "created_at": "2026-01-01T00:00:00.000Z",
    "updated_at": "2026-01-01T00:00:00.000Z",
}

FIXTURE_RUN = {
    "id": "run_123",
    "tenant_id": "tenant_1",
    "suite_id": "suite_123",
    "domain_key": "support",
    "intent_key": "refund",
    "execution_mode": "liya_intent",
    "triggered_by": "api",
    "status": "pending",
    "stage": None,
    "progress": 0,
    "mean_score": None,
    "dimension_scores": None,
    "cases_total": 1,
    "cases_passed": 0,
    "started_at": "2026-01-01T00:00:00.000Z",
    "completed_at": None,
    "error": None,
    "judge_total_cost_usd": None,
    "judge_model": None,
    "judge_calls": None,
    "judge_failures": None,
    "judge_cap_reached": False,
    "model_override": None,
}


@pytest.fixture
def client():
    with LiyaEngine(api_key="liya_test_key", base_url=BASE_URL) as c:
        yield c


@respx.mock
def test_list_datasets(client):
    respx.get(f"{BASE_URL}/v1/evals/datasets").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"datasets": [FIXTURE_DATASET]}})
    )
    datasets = client.evaluations.datasets.list()
    assert len(datasets) == 1
    assert datasets[0].name == "Support Replies"


@respx.mock
def test_get_dataset_with_cases(client):
    respx.get(f"{BASE_URL}/v1/evals/datasets/ds_123").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"dataset": {**FIXTURE_DATASET, "cases": [FIXTURE_CASE]}}})
    )
    dataset = client.evaluations.datasets.get("ds_123")
    assert dataset.cases is not None
    assert len(dataset.cases) == 1


@respx.mock
def test_create_dataset(client):
    respx.post(f"{BASE_URL}/v1/evals/datasets").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"id": "ds_new", "name": "New Dataset", "description": None, "case_count": 0, "created_at": "2026-01-01T00:00:00.000Z"}})
    )
    created = client.evaluations.datasets.create(name="New Dataset")
    assert created.id == "ds_new"


@respx.mock
def test_update_and_delete_dataset(client):
    respx.patch(f"{BASE_URL}/v1/evals/datasets/ds_123").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"dataset": {**FIXTURE_DATASET, "name": "Renamed"}}})
    )
    updated = client.evaluations.datasets.update("ds_123", name="Renamed")
    assert updated.name == "Renamed"

    respx.delete(f"{BASE_URL}/v1/evals/datasets/ds_123").mock(return_value=httpx.Response(200, json={"success": True}))
    client.evaluations.datasets.delete("ds_123")


@respx.mock
def test_import_cases(client):
    respx.post(f"{BASE_URL}/v1/evals/datasets/ds_123/import").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"imported": 2}})
    )
    imported = client.evaluations.datasets.import_cases("ds_123", [{"input": {"q": "a"}}, {"input": {"q": "b"}}])
    assert imported == 2


@respx.mock
def test_list_and_clone_templates(client):
    respx.get(f"{BASE_URL}/v1/evals/datasets/templates").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"templates": [{"id": "tpl_1", "name": "Starter", "description": None, "case_count": 3, "example_cases": []}]}})
    )
    templates = client.evaluations.datasets.templates.list()
    assert len(templates) == 1

    respx.post(f"{BASE_URL}/v1/evals/datasets/templates/tpl_1/clone").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"dataset": {**FIXTURE_DATASET, "id": "ds_cloned"}}})
    )
    cloned = client.evaluations.datasets.templates.clone("tpl_1")
    assert cloned.id == "ds_cloned"


@respx.mock
def test_case_crud(client):
    respx.post(f"{BASE_URL}/v1/evals/datasets/ds_123/cases").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"case": FIXTURE_CASE}})
    )
    created = client.evaluations.cases.create("ds_123", input={"q": "hi"})
    assert created.id == "case_123"

    respx.patch(f"{BASE_URL}/v1/evals/cases/case_123").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"case": {**FIXTURE_CASE, "notes": "flagged"}}})
    )
    updated = client.evaluations.cases.update("case_123", notes="flagged")
    assert updated.notes == "flagged"

    respx.delete(f"{BASE_URL}/v1/evals/cases/case_123").mock(return_value=httpx.Response(200, json={"success": True}))
    client.evaluations.cases.delete("case_123")


@respx.mock
def test_suite_crud(client):
    respx.get(f"{BASE_URL}/v1/evals/suites").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"suites": [FIXTURE_SUITE]}})
    )
    suites = client.evaluations.suites.list()
    assert suites[0].custom_scorer_webhook_secret_set is False

    respx.post(f"{BASE_URL}/v1/evals/suites").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"suite": FIXTURE_SUITE}})
    )
    created = client.evaluations.suites.create(name="Refund Suite", domain_key="support", intent_key="refund", dataset_id="ds_123")
    assert created.id == "suite_123"

    respx.patch(f"{BASE_URL}/v1/evals/suites/suite_123").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"suite": {**FIXTURE_SUITE, "name": "Renamed Suite"}}})
    )
    updated = client.evaluations.suites.update("suite_123", name="Renamed Suite")
    assert updated.name == "Renamed Suite"

    respx.delete(f"{BASE_URL}/v1/evals/suites/suite_123").mock(return_value=httpx.Response(200, json={"success": True}))
    client.evaluations.suites.delete("suite_123")


@respx.mock
def test_set_baseline(client):
    respx.patch(f"{BASE_URL}/v1/evals/suites/suite_123/baseline").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"suite": {**FIXTURE_SUITE, "baseline_run_id": "run_123"}}})
    )
    suite = client.evaluations.suites.set_baseline("suite_123", "run_123")
    assert suite.baseline_run_id == "run_123"


@respx.mock
def test_run_suite_and_list_runs(client):
    respx.post(f"{BASE_URL}/v1/evals/suites/suite_123/run").mock(
        return_value=httpx.Response(202, json={"success": True, "data": {"run": FIXTURE_RUN}})
    )
    run = client.evaluations.suites.run("suite_123")
    assert run.status == "pending"

    respx.get(f"{BASE_URL}/v1/evals/suites/suite_123/runs").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"runs": [FIXTURE_RUN]}})
    )
    runs = client.evaluations.suites.list_runs("suite_123")
    assert len(runs) == 1


@respx.mock
def test_compare_models(client):
    respx.post(f"{BASE_URL}/v1/evals/suites/suite_123/compare-models").mock(
        return_value=httpx.Response(202, json={"success": True, "data": {
            "run_a": {**FIXTURE_RUN, "id": "run_a", "model_override": "gpt-4o-mini"},
            "run_b": {**FIXTURE_RUN, "id": "run_b", "model_override": "gpt-4o"},
        }})
    )
    result = client.evaluations.suites.compare_models("suite_123", "gpt-4o-mini", "gpt-4o")
    assert result["run_a"].model_override == "gpt-4o-mini"
    assert result["run_b"].model_override == "gpt-4o"


@respx.mock
def test_get_gate_reads_latest_run_without_triggering_one(client):
    respx.get(f"{BASE_URL}/v1/evals/suites/suite_123/gate").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"gate": {
            "suite_id": "suite_123", "gate_configured": True, "run_id": "run_123", "run_status": "completed",
            "gate_decision": "passed", "gate_failure_reasons": [], "evaluation_outcome": "passed",
            "mean_score": 4.5, "cases_total": 3, "cases_passed": 3, "completed_at": "2026-01-01T00:00:00.000Z",
        }}})
    )
    gate = client.evaluations.suites.get_gate("suite_123")
    assert gate.gate_decision == "passed"
    assert gate.run_id == "run_123"


@respx.mock
def test_check_gate_returns_resolved_decision(client):
    respx.post(f"{BASE_URL}/v1/evals/suites/suite_123/gate/check").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"gate": {
            "run_id": "run_456", "run_status": "completed", "gate_decision": "failed",
            "gate_failure_reasons": ["Pass rate 66.7% is below 80.0%."], "evaluation_outcome": "failed",
            "mean_score": 2.1, "cases_total": 3, "cases_passed": 2, "timed_out": False,
        }}})
    )
    gate = client.evaluations.suites.check_gate("suite_123", max_wait_seconds=90)
    assert gate.timed_out is False
    assert gate.gate_decision == "failed"
    assert "Pass rate 66.7% is below 80.0%." in gate.gate_failure_reasons


@respx.mock
def test_check_gate_reports_timed_out(client):
    respx.post(f"{BASE_URL}/v1/evals/suites/suite_123/gate/check").mock(
        return_value=httpx.Response(202, json={"success": True, "data": {"gate": {
            "run_id": "run_timeout", "run_status": "running", "gate_decision": "not_configured",
            "gate_failure_reasons": [], "evaluation_outcome": None, "mean_score": None,
            "cases_total": 3, "cases_passed": 1, "timed_out": True,
        }}})
    )
    gate = client.evaluations.suites.check_gate("suite_123", max_wait_seconds=1)
    assert gate.timed_out is True
    assert gate.run_id == "run_timeout"


@respx.mock
def test_review_create_and_delete(client):
    respx.post(f"{BASE_URL}/v1/evals/results/result_1/reviews").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"review": {
            "id": "rev_1", "tenant_id": "tenant_1", "run_result_id": "result_1", "reviewer_id": "key_1",
            "verdict": "agree", "corrected_score": None, "note": None, "created_at": "2026-01-01T00:00:00.000Z",
        }}})
    )
    review = client.evaluations.reviews.create("result_1", verdict="agree")
    assert review.verdict == "agree"

    respx.delete(f"{BASE_URL}/v1/evals/reviews/rev_1").mock(return_value=httpx.Response(200, json={"success": True}))
    client.evaluations.reviews.delete("rev_1")


@respx.mock
def test_runs_list_submit_get(client):
    respx.get(f"{BASE_URL}/v1/evals/runs").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"runs": [FIXTURE_RUN]}})
    )
    runs = client.evaluations.runs.list()
    assert len(runs) == 1

    respx.post(f"{BASE_URL}/v1/evals/runs").mock(
        return_value=httpx.Response(202, json={"success": True, "data": {"run_id": "run_ext"}})
    )
    run_id = client.evaluations.runs.submit(cases=[{"input": {"q": "a"}, "output": "the answer"}])
    assert run_id == "run_ext"

    respx.get(f"{BASE_URL}/v1/evals/runs/run_123").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {
            "id": "run_123", "status": "completed", "stage": None, "progress": 100, "mean_score": 4.5,
            "dimension_scores": {"llm_coherence": 4.5}, "cases_total": 1, "cases_passed": 1,
            "started_at": "2026-01-01T00:00:00.000Z", "completed_at": "2026-01-01T00:01:00.000Z", "error": None,
            "results": [{"case_id": "case_123", "passed": True, "scores": [], "latency_ms": 100, "error": None}],
        }})
    )
    run = client.evaluations.runs.get("run_123")
    assert run["status"] == "completed"


@respx.mock
def test_get_run_raises_typed_404(client):
    respx.get(f"{BASE_URL}/v1/evals/runs/missing").mock(
        return_value=httpx.Response(404, json={"success": False, "error": {"code": "NOT_FOUND", "message": "not found"}})
    )
    with pytest.raises(LiyaEngineAPIError) as exc_info:
        client.evaluations.runs.get("missing")
    assert exc_info.value.code == "NOT_FOUND"


@respx.mock
def test_cancel_and_resume_run(client):
    respx.post(f"{BASE_URL}/v1/evals/runs/run_123/cancel").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"run": {**FIXTURE_RUN, "status": "cancelled"}}})
    )
    cancelled = client.evaluations.runs.cancel("run_123")
    assert cancelled.status == "cancelled"

    respx.post(f"{BASE_URL}/v1/evals/runs/run_123/resume").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"run": {**FIXTURE_RUN, "status": "pending"}}})
    )
    resumed = client.evaluations.runs.resume("run_123")
    assert resumed.status == "pending"


@respx.mock
def test_compare_and_compare_pairwise(client):
    respx.get(f"{BASE_URL}/v1/evals/runs/run_123/compare", params={"against": "run_456"}).mock(
        return_value=httpx.Response(200, json={"success": True, "data": {
            "comparison": {"run_a": {}, "run_b": {}, "score_delta": {}, "winner": "run_a", "summary": "Run A wins."},
            "run_a": {}, "run_b": {},
        }})
    )
    stat = client.evaluations.runs.compare("run_123", "run_456")
    assert stat["comparison"]["winner"] == "run_a"

    respx.post(f"{BASE_URL}/v1/evals/runs/run_123/compare-pairwise").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {
            "comparison": {"cases_compared": 1, "total_cost_usd": 0.001, "unmatched_cases": 0}, "run_a": {}, "run_b": {},
        }})
    )
    pairwise = client.evaluations.runs.compare_pairwise("run_123", "run_456")
    assert pairwise["comparison"]["cases_compared"] == 1


@respx.mock
def test_score(client):
    respx.post(f"{BASE_URL}/v1/evals/score").mock(
        return_value=httpx.Response(200, json={"success": True, "data": {"passed": True, "score": 4, "checks": [{"check_type": "llm_coherence", "passed": True, "judge_score": 4}]}})
    )
    result = client.evaluations.score(input={"q": "hi"}, output="hello there")
    assert result["passed"] is True
    assert result["score"] == 4


# ── suites that run an agent or a workflow ────────────────────────────────────────────────────────────────

EMAIL_RISK = {"kind": "email", "count": 1, "label": "Can send a notification email"}


@respx.mock
def test_creates_an_agent_suite_with_the_agent_id_and_no_intent():
    route = respx.post(f"{BASE_URL}/v1/evals/suites").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"suite": {
            **FIXTURE_SUITE, "target_type": "agent", "target_id": "ag_1", "domain_key": None, "intent_key": None, "side_effects_acknowledged": True,
        }}})
    )
    suite = LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.suites.create(
        name="Mailer checks", agent_id="ag_1", dataset_id="ds_123", acknowledge_side_effects=True,
    )
    import json
    assert json.loads(route.calls.last.request.content) == {
        "name": "Mailer checks", "dataset_id": "ds_123", "target_type": "agent", "agent_id": "ag_1", "acknowledge_side_effects": True,
    }
    assert (suite.target_type, suite.target_id, suite.intent_key, suite.side_effects_acknowledged) == ("agent", "ag_1", None, True)


@respx.mock
def test_creates_a_workflow_suite():
    route = respx.post(f"{BASE_URL}/v1/evals/suites").mock(
        return_value=httpx.Response(201, json={"success": True, "data": {"suite": {**FIXTURE_SUITE, "target_type": "workflow", "target_id": "wf_1"}}})
    )
    LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.suites.create(name="Triage", workflow_id="wf_1", dataset_id="ds_123")
    import json
    assert json.loads(route.calls.last.request.content) == {"name": "Triage", "dataset_id": "ds_123", "target_type": "workflow", "workflow_id": "wf_1"}


@respx.mock
def test_an_intent_suite_is_created_exactly_as_before():
    route = respx.post(f"{BASE_URL}/v1/evals/suites").mock(return_value=httpx.Response(201, json={"success": True, "data": {"suite": FIXTURE_SUITE}}))
    suite = LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.suites.create(name="Refunds", domain_key="support", intent_key="refund", dataset_id="ds_123")
    import json
    assert json.loads(route.calls.last.request.content) == {"name": "Refunds", "dataset_id": "ds_123", "domain_key": "support", "intent_key": "refund"}
    # A suite from before targets existed has no target fields and is an intent.
    assert (suite.target_type, suite.target_id, suite.side_effects_acknowledged, suite.target) == ("intent", None, False, None)


@pytest.mark.parametrize("kwargs,message", [
    ({}, "needs domain_key and intent_key"),
    ({"domain_key": "support"}, "needs domain_key and intent_key"),
    ({"target_type": "agent"}, "needs agent_id"),
    ({"target_type": "workflow"}, "needs workflow_id"),
    ({"agent_id": "a", "intent_key": "i"}, "takes only agent_id"),
    ({"workflow_id": "w", "domain_key": "d"}, "takes only workflow_id"),
    ({"domain_key": "d", "intent_key": "i", "agent_id": "a", "target_type": "intent"}, "takes only domain_key and intent_key"),
    ({"target_type": "robot", "agent_id": "a"}, "target_type must be"),
])
def test_refuses_a_suite_that_does_not_say_what_it_runs_before_sending_anything(kwargs, message):
    with respx.mock:  # no route: any request would fail the test
        with pytest.raises(ValueError, match=message):
            LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.suites.create(name="x", dataset_id="ds_123", **kwargs)


@respx.mock
def test_a_refusal_for_unacknowledged_side_effects_carries_what_could_happen():
    respx.post(f"{BASE_URL}/v1/evals/suites").mock(return_value=httpx.Response(409, json={"success": False, "error": {
        "code": "SIDE_EFFECTS_NOT_ACKNOWLEDGED", "message": "Running this agent really runs it: can send a notification email.", "details": {"side_effects": [EMAIL_RISK]},
    }}))
    with pytest.raises(LiyaEngineAPIError) as caught:
        LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.suites.create(name="Mailer", agent_id="ag_1", dataset_id="ds_123")
    assert caught.value.status == 409
    assert caught.value.code == "SIDE_EFFECTS_NOT_ACKNOWLEDGED"
    assert caught.value.details["side_effects"] == [EMAIL_RISK]


@respx.mock
def test_filters_suites_by_target_and_reads_the_target_summary():
    route = respx.get(f"{BASE_URL}/v1/evals/suites").mock(return_value=httpx.Response(200, json={"success": True, "data": {"suites": [{
        **FIXTURE_SUITE, "target_type": "agent", "target_id": "ag_1", "domain_key": None, "intent_key": None,
        "target": {"type": "agent", "id": "ag_1", "key": "mailer", "name": "Mailer", "exists": True, "side_effects": [EMAIL_RISK], "side_effects_status": "needs_review"},
    }]}}))
    suites = LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.suites.list(target_type="agent", target_id="ag_1")
    query = route.calls.last.request.url.params
    assert query["target_type"] == "agent" and query["target_id"] == "ag_1"
    assert suites[0].target.side_effects_status == "needs_review"
    assert suites[0].target.side_effects[0].kind == "email"


@respx.mock
def test_acknowledging_and_withdrawing_on_update():
    route = respx.patch(f"{BASE_URL}/v1/evals/suites/suite_123").mock(return_value=httpx.Response(200, json={"success": True, "data": {"suite": FIXTURE_SUITE}}))
    suites = LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.suites
    suites.update("suite_123", acknowledge_side_effects=True)
    suites.update("suite_123", acknowledge_side_effects=False)
    import json
    assert [json.loads(c.request.content) for c in route.calls] == [{"acknowledge_side_effects": True}, {"acknowledge_side_effects": False}]


@respx.mock
def test_lists_what_a_suite_can_run():
    respx.get(f"{BASE_URL}/v1/evals/targets").mock(return_value=httpx.Response(200, json={"success": True, "data": {
        "intents": [], "agents": [{"id": "ag_1", "key": "mailer", "name": "Mailer", "status": "draft", "domain_key": None, "side_effects": [EMAIL_RISK]}], "workflows": [],
        "prompts": [{"id": "p_1", "key": "voice", "name": "Voice", "status": "published", "bound_intents": [{"domain_key": "support", "intent_key": "answer", "name": "Answer"}]}],
    }}))
    options = LiyaEngine(api_key="k", base_url=BASE_URL).evaluations.targets.list()
    assert options.agents[0]["side_effects"][0]["kind"] == "email"
    assert options.prompts[0]["bound_intents"][0]["intent_key"] == "answer"
