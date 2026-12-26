from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, cast
from urllib.parse import quote, urlencode

from .._http import HttpClient


@dataclass(frozen=True)
class EvalDataset:
    id: str
    tenant_id: str
    name: str
    description: Optional[str]
    created_at: str
    updated_at: str
    # Present only on datasets.get() — the single-dataset fetch. list()/create() return a lighter shape.
    cases: Optional[List["EvalCase"]] = None

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalDataset":
        cases = data.get("cases")
        return cls(
            id=data["id"],
            tenant_id=data["tenant_id"],
            name=data["name"],
            description=data.get("description"),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            cases=[EvalCase._from_dict(c) for c in cases] if cases is not None else None,
        )


@dataclass(frozen=True)
class EvalCase:
    id: str
    tenant_id: str
    # Null for an ephemeral case created inline by a run submission.
    dataset_id: Optional[str]
    input: Any
    message: Optional[str]
    expected_output: Any
    notes: Optional[str]
    created_at: str

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalCase":
        return cls(
            id=data["id"],
            tenant_id=data["tenant_id"],
            dataset_id=data.get("dataset_id"),
            input=data.get("input"),
            message=data.get("message"),
            expected_output=data.get("expected_output"),
            notes=data.get("notes"),
            created_at=data["created_at"],
        )


@dataclass(frozen=True)
class CreatedEvalDataset:
    id: str
    name: str
    description: Optional[str]
    case_count: int
    created_at: str

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "CreatedEvalDataset":
        return cls(
            id=data["id"], name=data["name"], description=data.get("description"),
            case_count=data["case_count"], created_at=data["created_at"],
        )


@dataclass(frozen=True)
class EvalDatasetTemplate:
    id: str
    name: str
    description: Optional[str]
    case_count: int
    example_cases: List[Dict[str, Any]]

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalDatasetTemplate":
        return cls(
            id=data["id"], name=data["name"], description=data.get("description"),
            case_count=data["case_count"], example_cases=data.get("example_cases", []),
        )


@dataclass(frozen=True)
class EvalSideEffect:
    """Something running an agent or workflow could do for real: call one of your actions, notify, stop for approval, and so on."""

    kind: str
    count: int
    label: str

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalSideEffect":
        return cls(kind=data["kind"], count=data.get("count", 1), label=data.get("label", data["kind"]))


@dataclass(frozen=True)
class EvalSuiteTarget:
    """What a suite runs, by name, as of the last read. Present when listing suites.

    side_effects_status: "none" (nothing to accept), "acknowledged" (exactly this list was accepted), "needs_acknowledgement"
    (not accepted yet) or "needs_review" (the target can now do more than was accepted, so a run is refused until it is accepted again).
    """

    type: str
    id: Optional[str]
    key: Optional[str]
    name: str
    exists: bool
    side_effects: List[EvalSideEffect]
    side_effects_status: str

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalSuiteTarget":
        return cls(
            type=data["type"], id=data.get("id"), key=data.get("key"), name=data.get("name", ""), exists=data.get("exists", True),
            side_effects=[EvalSideEffect._from_dict(r) for r in data.get("side_effects", [])],
            side_effects_status=data.get("side_effects_status", "none"),
        )


@dataclass(frozen=True)
class EvalTargetOptions:
    """Everything a suite can run. A prompt cannot run alone, so it is tested through the intents listed under bound_intents.

    intents, agents, workflows and prompts are lists of dicts: agents and workflows carry ``id``, ``key``, ``name``, ``status``, ``domain_key``
    and ``side_effects`` (a list of dicts with ``kind``, ``count``, ``label``); prompts carry ``bound_intents``.
    """

    intents: List[Dict[str, Any]]
    agents: List[Dict[str, Any]]
    workflows: List[Dict[str, Any]]
    prompts: List[Dict[str, Any]]

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalTargetOptions":
        return cls(intents=data.get("intents", []), agents=data.get("agents", []), workflows=data.get("workflows", []), prompts=data.get("prompts", []))


@dataclass(frozen=True)
class EvalSuite:
    """Binds a Dataset to one thing to run: an intent, an agent or a workflow. At most one custom scorer, either kind."""

    id: str
    tenant_id: str
    name: str
    # For an intent, its domain. For an agent or workflow, the domain it belongs to, when it has one.
    domain_key: Optional[str]
    # Only an intent suite has one.
    intent_key: Optional[str]
    dataset_id: str
    custom_scorer_expression: Optional[str]
    custom_scorer_label: Optional[str]
    custom_scorer_webhook_url: Optional[str]
    # The webhook secret itself is never returned after initial submission — only whether one is set.
    custom_scorer_webhook_secret_set: bool
    baseline_run_id: Optional[str]
    # None means no gate is configured — every run of this suite reports gate_decision "not_configured".
    gate_policy: Optional[Dict[str, Any]]
    created_at: str
    updated_at: str
    # "intent", "agent" or "workflow". A suite from before targets existed is an intent.
    target_type: str = "intent"
    # The agent or workflow id. None for an intent suite.
    target_id: Optional[str] = None
    # For an agent or workflow suite: whether the exact list of side effects was accepted.
    side_effects_acknowledged: bool = False
    target: Optional[EvalSuiteTarget] = None

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalSuite":
        return cls(
            id=data["id"], tenant_id=data["tenant_id"], name=data["name"],
            domain_key=data.get("domain_key"), intent_key=data.get("intent_key"), dataset_id=data["dataset_id"],
            custom_scorer_expression=data.get("custom_scorer_expression"),
            custom_scorer_label=data.get("custom_scorer_label"),
            custom_scorer_webhook_url=data.get("custom_scorer_webhook_url"),
            custom_scorer_webhook_secret_set=data.get("custom_scorer_webhook_secret_set", False),
            baseline_run_id=data.get("baseline_run_id"),
            gate_policy=data.get("gate_policy"),
            created_at=data["created_at"], updated_at=data["updated_at"],
            target_type=data.get("target_type") or "intent", target_id=data.get("target_id"),
            side_effects_acknowledged=bool(data.get("side_effects_acknowledged", False)),
            target=EvalSuiteTarget._from_dict(data["target"]) if data.get("target") else None,
        )


@dataclass(frozen=True)
class EvalRun:
    """Always async — creation endpoints return this in 'pending' status; poll runs.get() for progress/results."""

    id: str
    tenant_id: str
    # Null for an execution_mode 'external_output' run — no suite/domain/intent is involved.
    suite_id: Optional[str]
    domain_key: Optional[str]
    intent_key: Optional[str]
    execution_mode: str
    triggered_by: str
    status: str
    stage: Optional[str]
    progress: int
    mean_score: Optional[float]
    dimension_scores: Optional[Dict[str, float]]
    cases_total: int
    cases_passed: int
    started_at: str
    completed_at: Optional[str]
    error: Optional[str]
    judge_total_cost_usd: Optional[float]
    judge_model: Optional[str]
    judge_calls: Optional[int]
    judge_failures: Optional[int]
    judge_cap_reached: bool
    model_override: Optional[str]
    # Aggregate across every case result — distinct from gate_decision, which also weighs the suite's own thresholds.
    evaluation_outcome: Optional[str] = None
    # "not_configured" when the suite has no gate_policy — every run of that suite reports this until one is set.
    gate_decision: Optional[str] = None
    # Populated only when gate_decision is "failed" — one entry per threshold the run missed.
    gate_failure_reasons: Optional[List[str]] = None

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalRun":
        return cls(
            id=data["id"], tenant_id=data["tenant_id"], suite_id=data.get("suite_id"),
            domain_key=data.get("domain_key"), intent_key=data.get("intent_key"),
            execution_mode=data["execution_mode"], triggered_by=data["triggered_by"], status=data["status"],
            stage=data.get("stage"), progress=data["progress"], mean_score=data.get("mean_score"),
            dimension_scores=data.get("dimension_scores"), cases_total=data["cases_total"],
            cases_passed=data["cases_passed"], started_at=data["started_at"], completed_at=data.get("completed_at"),
            error=data.get("error"), judge_total_cost_usd=data.get("judge_total_cost_usd"),
            judge_model=data.get("judge_model"), judge_calls=data.get("judge_calls"),
            judge_failures=data.get("judge_failures"), judge_cap_reached=data.get("judge_cap_reached", False),
            model_override=data.get("model_override"),
            evaluation_outcome=data.get("evaluation_outcome"),
            gate_decision=data.get("gate_decision"),
            gate_failure_reasons=data.get("gate_failure_reasons"),
        )


@dataclass(frozen=True)
class EvalGateStatus:
    """The latest finished run's gate result for one suite — see EvalSuitesResource.get_gate()."""

    suite_id: str
    # False when the suite has no gate_policy at all.
    gate_configured: bool
    # None if the suite has never finished a run.
    run_id: Optional[str]
    run_status: Optional[str]
    gate_decision: str
    gate_failure_reasons: List[str]
    evaluation_outcome: Optional[str]
    mean_score: Optional[float]
    cases_total: Optional[int]
    cases_passed: Optional[int]
    completed_at: Optional[str]

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalGateStatus":
        return cls(
            suite_id=data["suite_id"], gate_configured=data["gate_configured"],
            run_id=data.get("run_id"), run_status=data.get("run_status"),
            gate_decision=data["gate_decision"], gate_failure_reasons=data.get("gate_failure_reasons") or [],
            evaluation_outcome=data.get("evaluation_outcome"), mean_score=data.get("mean_score"),
            cases_total=data.get("cases_total"), cases_passed=data.get("cases_passed"),
            completed_at=data.get("completed_at"),
        )


@dataclass(frozen=True)
class EvalGateCheckResult:
    """The result of a synchronous run-and-await gate check — see EvalSuitesResource.check_gate()."""

    run_id: str
    run_status: str
    gate_decision: str
    gate_failure_reasons: List[str]
    evaluation_outcome: Optional[str]
    mean_score: Optional[float]
    cases_total: int
    cases_passed: int
    # True when max_wait_seconds elapsed before the run finished — poll runs.get(run_id) from here.
    timed_out: bool

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalGateCheckResult":
        return cls(
            run_id=data["run_id"], run_status=data["run_status"], gate_decision=data["gate_decision"],
            gate_failure_reasons=data.get("gate_failure_reasons") or [],
            evaluation_outcome=data.get("evaluation_outcome"), mean_score=data.get("mean_score"),
            cases_total=data["cases_total"], cases_passed=data["cases_passed"], timed_out=data["timed_out"],
        )


@dataclass(frozen=True)
class EvalReview:
    """A human reviewer's verdict on one case result's judge score, independent of who triggered the run."""

    id: str
    tenant_id: str
    run_result_id: str
    reviewer_id: str
    verdict: str
    # 1-5. Only meaningful when verdict is 'override'.
    corrected_score: Optional[float]
    note: Optional[str]
    created_at: str

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "EvalReview":
        return cls(
            id=data["id"], tenant_id=data["tenant_id"], run_result_id=data["run_result_id"],
            reviewer_id=data["reviewer_id"], verdict=data["verdict"], corrected_score=data.get("corrected_score"),
            note=data.get("note"), created_at=data["created_at"],
        )


def _query(**params: Any) -> str:
    pairs = {k: v for k, v in params.items() if v is not None}
    return f"?{urlencode(pairs)}" if pairs else ""


class EvalDatasetTemplatesResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> List[EvalDatasetTemplate]:
        data = self._http.get("/v1/evals/datasets/templates")
        return [EvalDatasetTemplate._from_dict(t) for t in data["templates"]]

    def clone(self, id: str) -> EvalDataset:
        data = self._http.post(f"/v1/evals/datasets/templates/{quote(id)}/clone")
        return EvalDataset._from_dict(data["dataset"])


class EvalDatasetsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http
        self.templates = EvalDatasetTemplatesResource(http)

    def list(self) -> List[EvalDataset]:
        data = self._http.get("/v1/evals/datasets")
        return [EvalDataset._from_dict(d) for d in data["datasets"]]

    def get(self, id: str) -> EvalDataset:
        data = self._http.get(f"/v1/evals/datasets/{quote(id)}")
        return EvalDataset._from_dict(data["dataset"])

    def create(
        self, *, name: str, description: Optional[str] = None, cases: Optional[List[Dict[str, Any]]] = None,
    ) -> CreatedEvalDataset:
        """Response shape here is narrower than EvalDataset (no updated_at, no cases array — just a case_count)."""
        body: Dict[str, Any] = {"name": name}
        if description is not None:
            body["description"] = description
        if cases is not None:
            body["cases"] = cases
        data = self._http.post("/v1/evals/datasets", body)
        return CreatedEvalDataset._from_dict(data)

    def update(self, id: str, *, name: Optional[str] = None, description: Optional[str] = None) -> EvalDataset:
        body: Dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if description is not None:
            body["description"] = description
        data = self._http.patch(f"/v1/evals/datasets/{quote(id)}", body)
        return EvalDataset._from_dict(data["dataset"])

    def delete(self, id: str) -> None:
        self._http.delete(f"/v1/evals/datasets/{quote(id)}")

    def import_cases(self, id: str, cases: List[Dict[str, Any]]) -> int:
        """Plain JSON body, not multipart — you already have structured data if you're calling the API directly."""
        data = self._http.post(f"/v1/evals/datasets/{quote(id)}/import", {"cases": cases})
        return cast(int, data["imported"])


class EvalCasesResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(
        self, dataset_id: str, *, input: Dict[str, Any],
        message: Optional[str] = None, expected_output: Any = None, notes: Optional[str] = None,
    ) -> EvalCase:
        body: Dict[str, Any] = {"input": input}
        if message is not None:
            body["message"] = message
        if expected_output is not None:
            body["expected_output"] = expected_output
        if notes is not None:
            body["notes"] = notes
        data = self._http.post(f"/v1/evals/datasets/{quote(dataset_id)}/cases", body)
        return EvalCase._from_dict(data["case"])

    def update(
        self, case_id: str, *, input: Optional[Dict[str, Any]] = None,
        message: Optional[str] = None, expected_output: Any = None, notes: Optional[str] = None,
    ) -> EvalCase:
        body: Dict[str, Any] = {}
        if input is not None:
            body["input"] = input
        if message is not None:
            body["message"] = message
        if expected_output is not None:
            body["expected_output"] = expected_output
        if notes is not None:
            body["notes"] = notes
        data = self._http.patch(f"/v1/evals/cases/{quote(case_id)}", body)
        return EvalCase._from_dict(data["case"])

    def delete(self, case_id: str) -> None:
        self._http.delete(f"/v1/evals/cases/{quote(case_id)}")


class EvalTargetsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> EvalTargetOptions:
        """What a suite can run, with what running each agent or workflow could do."""
        return EvalTargetOptions._from_dict(self._http.get("/v1/evals/targets"))


class EvalSuitesResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self, *, domain_key: Optional[str] = None, intent_key: Optional[str] = None,
        target_type: Optional[str] = None, target_id: Optional[str] = None,
    ) -> List[EvalSuite]:
        qs = _query(domain_key=domain_key, intent_key=intent_key, target_type=target_type, target_id=target_id)
        data = self._http.get(f"/v1/evals/suites{qs}")
        return [EvalSuite._from_dict(s) for s in data["suites"]]

    def create(
        self, *, name: str, dataset_id: str,
        domain_key: Optional[str] = None, intent_key: Optional[str] = None,
        agent_id: Optional[str] = None, workflow_id: Optional[str] = None, policy_id: Optional[str] = None,
        target_type: Optional[str] = None, acknowledge_side_effects: Optional[bool] = None,
        custom_scorer_expression: Optional[str] = None, custom_scorer_label: Optional[str] = None,
        custom_scorer_webhook_url: Optional[str] = None, custom_scorer_webhook_secret: Optional[str] = None,
        gate_policy: Optional[Dict[str, Any]] = None,
    ) -> EvalSuite:
        """Create a suite that runs an intent (``domain_key`` + ``intent_key``), an agent (``agent_id``), a workflow (``workflow_id``)
        or checks a guardrail policy (``policy_id``: no model, no cost, nothing to acknowledge; a case's expected output is like ``{"action": "block"}``).

        ``target_type`` is worked out from which of those you pass, and may be given to be explicit. A suite takes only its own kind's fields.

        An agent or workflow really runs during an evaluation. If it could do something real (call an action, send a notification, stop for
        approval, start a workflow...), the API refuses with ``LiyaEngineAPIError`` code ``SIDE_EFFECTS_NOT_ACKNOWLEDGED`` and lists what could
        happen in ``error.details["side_effects"]``, until ``acknowledge_side_effects=True``. Only that exact list is accepted: if the target later
        gains a capability, runs are refused with ``SIDE_EFFECTS_CHANGED`` until it is acknowledged again (see ``update``).

        A suite has at most one custom scorer — either an expression or a webhook, not both.

        gate_policy: e.g. {"schema_version": 1, "require_passed_outcome": True, "min_pass_rate": 0.8}
        — blocks promotion when a run's aggregate outcome/pass-rate/mean-score misses a threshold.
        See EvalRun.gate_decision on the runs this suite produces.
        """
        kind = target_type or ("agent" if agent_id else "workflow" if workflow_id else "guardrail_policy" if policy_id else "intent")
        if kind not in ("intent", "agent", "workflow", "guardrail_policy"):
            raise ValueError('target_type must be "intent", "agent", "workflow" or "guardrail_policy".')
        needs = {"intent": "domain_key and intent_key", "agent": "agent_id", "workflow": "workflow_id", "guardrail_policy": "policy_id"}[kind]
        have = {"intent": bool(domain_key and intent_key), "agent": bool(agent_id), "workflow": bool(workflow_id), "guardrail_policy": bool(policy_id)}[kind]
        if not have:
            raise ValueError(f"A {kind} suite needs {needs}.")
        stray = {"intent": agent_id or workflow_id or policy_id, "agent": workflow_id or policy_id or domain_key or intent_key, "workflow": agent_id or policy_id or domain_key or intent_key, "guardrail_policy": agent_id or workflow_id or domain_key or intent_key}[kind]
        if stray:
            raise ValueError(f"A {kind} suite takes only {needs}, not the fields of another kind.")
        body: Dict[str, Any] = {"name": name, "dataset_id": dataset_id}
        if kind == "intent":
            body.update({"domain_key": domain_key, "intent_key": intent_key})
        elif kind == "guardrail_policy":
            body.update({"target_type": kind, "policy_id": policy_id})
        else:
            body.update({"target_type": kind, "agent_id" if kind == "agent" else "workflow_id": agent_id or workflow_id})
        optional = {
            "acknowledge_side_effects": acknowledge_side_effects,
            "custom_scorer_expression": custom_scorer_expression, "custom_scorer_label": custom_scorer_label,
            "custom_scorer_webhook_url": custom_scorer_webhook_url, "custom_scorer_webhook_secret": custom_scorer_webhook_secret,
            "gate_policy": gate_policy,
        }
        body.update({k: v for k, v in optional.items() if v is not None})
        data = self._http.post("/v1/evals/suites", body)
        return EvalSuite._from_dict(data["suite"])

    def update(
        self, id: str, *, name: Optional[str] = None, dataset_id: Optional[str] = None,
        acknowledge_side_effects: Optional[bool] = None,
        custom_scorer_expression: Optional[str] = None, custom_scorer_label: Optional[str] = None,
        custom_scorer_webhook_url: Optional[str] = None, custom_scorer_webhook_secret: Optional[str] = None,
        gate_policy: Optional[Dict[str, Any]] = None,
    ) -> EvalSuite:
        """Does not allow changing what the suite runs — that is a new suite, with its own baseline.

        ``acknowledge_side_effects`` is for an agent or workflow suite only: True accepts what the target can do now (a capability added since
        needs this again), False withdraws the acknowledgement.
        """
        body: Dict[str, Any] = {}
        optional = {
            "acknowledge_side_effects": acknowledge_side_effects, "name": name, "dataset_id": dataset_id, "custom_scorer_expression": custom_scorer_expression,
            "custom_scorer_label": custom_scorer_label, "custom_scorer_webhook_url": custom_scorer_webhook_url,
            "custom_scorer_webhook_secret": custom_scorer_webhook_secret, "gate_policy": gate_policy,
        }
        body.update({k: v for k, v in optional.items() if v is not None})
        data = self._http.patch(f"/v1/evals/suites/{quote(id)}", body)
        return EvalSuite._from_dict(data["suite"])

    def delete(self, id: str) -> None:
        self._http.delete(f"/v1/evals/suites/{quote(id)}")

    def set_baseline(self, id: str, run_id: Optional[str]) -> EvalSuite:
        """Every later completed run of this suite is auto-compared against whichever run is pinned here. Pass None to clear."""
        data = self._http.patch(f"/v1/evals/suites/{quote(id)}/baseline", {"run_id": run_id})
        return EvalSuite._from_dict(data["suite"])

    def run(self, id: str, *, model: Optional[str] = None) -> EvalRun:
        """
        Calls the suite's real intent for every case in its dataset and scores each response — the
        API-key counterpart to the dashboard's "run a suite" button. Returns immediately with a
        'pending' run; poll runs.get(). Budget-gated against the tenant's monthly Evals quota.
        """
        body = {"model": model} if model is not None else None
        data = self._http.post(f"/v1/evals/suites/{quote(id)}/run", body)
        return EvalRun._from_dict(data["run"])

    def list_runs(self, id: str) -> List[EvalRun]:
        data = self._http.get(f"/v1/evals/suites/{quote(id)}/runs")
        return [EvalRun._from_dict(r) for r in data["runs"]]

    def compare_models(self, id: str, model_a: str, model_b: str) -> Dict[str, EvalRun]:
        """Creates two ordinary runs against different force_model overrides — compare afterward via runs.compare()/compare_pairwise()."""
        data = self._http.post(f"/v1/evals/suites/{quote(id)}/compare-models", {"model_a": model_a, "model_b": model_b})
        return {"run_a": EvalRun._from_dict(data["run_a"]), "run_b": EvalRun._from_dict(data["run_b"])}

    def get_gate(self, id: str) -> EvalGateStatus:
        """Reads the latest finished run's gate result — never triggers a run. For a synchronous test-and-gate call, use check_gate()."""
        data = self._http.get(f"/v1/evals/suites/{quote(id)}/gate")
        return EvalGateStatus._from_dict(data["gate"])

    def check_gate(self, id: str, *, model: Optional[str] = None, max_wait_seconds: int = 60) -> EvalGateCheckResult:
        """The CI-facing release gate: triggers a real run of this suite (same execution path as run() — same
        budget gating, audit logging, evidence capture) and blocks until the gate resolves, so a pipeline step
        gets a synchronous pass/fail instead of hand-rolling run+poll logic.

        A suite with no gate_policy always resolves with gate_decision "not_configured" — configure one via
        update() first, or this call will never block a pipeline on its own.

        If max_wait_seconds elapses first, resolves with timed_out=True and a run_id — poll runs.get(run_id)
        from there rather than calling this again (that starts a second run).
        """
        wait_seconds = min(max(max_wait_seconds, 1), 280)
        body: Dict[str, Any] = {"max_wait_seconds": wait_seconds}
        if model is not None:
            body["model"] = model
        # A few seconds of slack over the server's own bound so the client
        # timeout never fires a beat before the server would have responded.
        data = self._http.post_long_running(f"/v1/evals/suites/{quote(id)}/gate/check", body, wait_seconds + 10)
        return EvalGateCheckResult._from_dict(data["gate"])


class EvalReviewsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(
        self, result_id: str, *, verdict: str, corrected_score: Optional[float] = None, note: Optional[str] = None,
    ) -> EvalReview:
        """verdict is one of agree|override|flag. corrected_score (1-5) is required when verdict is 'override'."""
        body: Dict[str, Any] = {"verdict": verdict}
        if corrected_score is not None:
            body["corrected_score"] = corrected_score
        if note is not None:
            body["note"] = note
        data = self._http.post(f"/v1/evals/results/{quote(result_id)}/reviews", body)
        return EvalReview._from_dict(data["review"])

    def delete(self, id: str) -> None:
        self._http.delete(f"/v1/evals/reviews/{quote(id)}")


class EvalRunsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self, *, suite_id: Optional[str] = None) -> List[EvalRun]:
        qs = _query(suite_id=suite_id)
        data = self._http.get(f"/v1/evals/runs{qs}")
        return [EvalRun._from_dict(r) for r in data["runs"]]

    def submit(
        self, *, dataset_id: Optional[str] = None, cases: List[Dict[str, Any]],
        custom_scorer_expression: Optional[str] = None, custom_scorer_webhook_url: Optional[str] = None,
        custom_scorer_webhook_secret: Optional[str] = None,
    ) -> str:
        """
        Submit a batch of already-generated (input, output) pairs for async scoring — no
        domain/intent/engine.execute() involved, the runner just scores what you already produced.
        Returns a run id immediately; poll get(). Capped at 100 cases per request.
        """
        body: Dict[str, Any] = {"cases": cases}
        if dataset_id is not None:
            body["dataset_id"] = dataset_id
        if custom_scorer_expression is not None:
            body["custom_scorer_expression"] = custom_scorer_expression
        if custom_scorer_webhook_url is not None:
            body["custom_scorer_webhook_url"] = custom_scorer_webhook_url
        if custom_scorer_webhook_secret is not None:
            body["custom_scorer_webhook_secret"] = custom_scorer_webhook_secret
        data = self._http.post("/v1/evals/runs", body)
        return cast(str, data["run_id"])

    def get(self, id: str) -> Dict[str, Any]:
        return cast(Dict[str, Any], self._http.get(f"/v1/evals/runs/{quote(id)}"))

    def cancel(self, id: str) -> EvalRun:
        """Cooperative — the worker checks before its next case and stops there; the case in progress isn't scored."""
        data = self._http.post(f"/v1/evals/runs/{quote(id)}/cancel")
        return EvalRun._from_dict(data["run"])

    def resume(self, id: str) -> EvalRun:
        """
        Only a 'failed' run can be resumed. Already-scored cases are skipped — this continues from
        where the run stopped rather than re-billing every case. Works for both execution modes.
        """
        data = self._http.post(f"/v1/evals/runs/{quote(id)}/resume")
        return EvalRun._from_dict(data["run"])

    def compare(self, id: str, against: str) -> Dict[str, Any]:
        """Statistical comparison (pass rate, mean score, cost/latency deltas, significance test)."""
        return cast(Dict[str, Any], self._http.get(f"/v1/evals/runs/{quote(id)}/compare?against={quote(against)}"))

    def compare_pairwise(self, id: str, against: str) -> Dict[str, Any]:
        """Real LLM judge calls, cost-incurring — picks a winner (a/b/tie) per shared case. Both runs must share the same intent_key."""
        return cast(Dict[str, Any], self._http.post(f"/v1/evals/runs/{quote(id)}/compare-pairwise", {"against": against}))


class EvaluationsResource:
    """
    Evaluation Studio — Datasets/Cases/Suites/Runs/Reviews, plus standalone scoring (score()).
    Mirrors the full /v1/evals surface (see openapi.yaml). A Suite binds a Dataset to one intent, agent or workflow;
    suites.run() runs it for real and scores what it produces, while runs.submit()/score()
    score a response you already generated yourself.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http
        self.datasets = EvalDatasetsResource(http)
        self.cases = EvalCasesResource(http)
        self.suites = EvalSuitesResource(http)
        self.targets = EvalTargetsResource(http)  # what a suite can run: intents, agents, workflows, prompts
        self.runs = EvalRunsResource(http)
        self.reviews = EvalReviewsResource(http)

    def score(
        self, *, input: Dict[str, Any], output: str,
        expected_output: Any = None, message: Optional[str] = None, custom_scorer_expression: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Score one (input, output) pair synchronously — no domain, intent, or dataset required."""
        body: Dict[str, Any] = {"input": input, "output": output}
        if expected_output is not None:
            body["expected_output"] = expected_output
        if message is not None:
            body["message"] = message
        if custom_scorer_expression is not None:
            body["custom_scorer_expression"] = custom_scorer_expression
        return cast(Dict[str, Any], self._http.post("/v1/evals/score", body))
