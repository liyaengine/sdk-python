"""The stateless guardrail check: screen text from your own systems against a policy, with no intent, agent or domain involved.

The rules call no model and cost nothing. A request over 200,000 characters in total is refused with 413 ``CONTENT_TOO_LARGE``
(raised as ``LiyaEngineAPIError``).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional, Union, cast

from .._http import HttpClient
from .guardrail_policies import GuardrailIssue

GuardrailAction = Literal["allow", "flag", "modify", "block"]


@dataclass(frozen=True)
class GuardrailCheckUsage:
    items: int
    characters: int
    # Policy model calls this check made. The rules call no model, so this is 0 unless the platform has the policy model on.
    model_calls: int
    # What those calls cost at the model's list price. It is also added to the project's usage and monthly cost.
    cost_usd: float
    input_tokens: int = 0
    output_tokens: int = 0
    # Policy model calls still running when the response was sent (a rule that stops a message early can return before the model answers;
    # the call still finishes and is billed to the project), and whether the figures above include everything.
    model_calls_pending: int = 0
    cost_complete: bool = True

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "GuardrailCheckUsage":
        return cls(items=data["items"], characters=data["characters"], model_calls=data["model_calls"], cost_usd=data["cost_usd"], input_tokens=data.get("input_tokens", 0), output_tokens=data.get("output_tokens", 0), model_calls_pending=data.get("model_calls_pending", 0), cost_complete=data.get("cost_complete", True))


@dataclass(frozen=True)
class GuardrailVerdict:
    """The verdict on one text. Act on ``action``; read ``categories`` for why."""
    # False when a stage blocked the content. A pass and a block both come back as 200.
    passed: bool
    action: GuardrailAction
    categories: List[str]
    # True when a check could not run in full (a model did not answer). It is not a decision.
    degraded: bool
    latency_ms: float
    issues: List[GuardrailIssue] = field(default_factory=list)
    # When action is "block": a sentence that is safe to show instead of calling a model.
    reply: Optional[str] = None
    # pre_llm: the text after any redaction.
    content: Optional[str] = None
    # post_llm: the answer after any stage changed it.
    response: Optional[Union[str, Dict[str, Any]]] = None
    fallback: Optional[str] = None
    should_retry: Optional[bool] = None

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "GuardrailVerdict":
        return cls(
            passed=data["passed"], action=data["action"], categories=data.get("categories", []),
            degraded=bool(data.get("degraded", False)), latency_ms=data.get("latency_ms", 0),
            issues=[GuardrailIssue._from_dict(i) for i in data.get("issues", [])],
            reply=data.get("reply"), content=data.get("content"), response=data.get("response"),
            fallback=data.get("fallback"), should_retry=data.get("should_retry"),
        )


@dataclass(frozen=True)
class GuardrailCheckResult:
    verdict: GuardrailVerdict
    usage: GuardrailCheckUsage

    @property
    def action(self) -> GuardrailAction:
        return self.verdict.action


@dataclass(frozen=True)
class GuardrailCheckBatchResult:
    results: List[GuardrailVerdict]
    usage: GuardrailCheckUsage


class GuardrailsResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    @staticmethod
    def _body(stage: str, policy_id: Optional[str], system_prompt: Optional[str]) -> Dict[str, Any]:
        body: Dict[str, Any] = {"stage": stage}
        if policy_id is not None:
            body["policy_id"] = policy_id
        if system_prompt is not None:
            body["system_prompt"] = system_prompt
        return body

    def check(
        self, *, stage: Literal["pre_llm", "post_llm"], content: Union[str, Dict[str, Any]],
        policy_id: Optional[str] = None, system_prompt: Optional[str] = None,
    ) -> GuardrailCheckResult:
        """Check one text. ``pre_llm`` is a user message, ``post_llm`` a model answer. Omit ``policy_id`` to use the workspace default.
        ``system_prompt`` (post_llm) lets an answer that repeats your instructions be caught."""
        body = self._body(stage, policy_id, system_prompt)
        body["content"] = content
        data = cast(Dict[str, Any], self._http.post("/v1/guardrails/check", body))
        return GuardrailCheckResult(verdict=GuardrailVerdict._from_dict(data), usage=GuardrailCheckUsage._from_dict(data["usage"]))

    def check_many(
        self, *, stage: Literal["pre_llm", "post_llm"], items: List[Union[str, Dict[str, Any]]],
        policy_id: Optional[str] = None, system_prompt: Optional[str] = None,
    ) -> GuardrailCheckBatchResult:
        """Check up to 20 texts in one call. The verdicts come back in order."""
        body = self._body(stage, policy_id, system_prompt)
        body["items"] = items
        data = cast(Dict[str, Any], self._http.post("/v1/guardrails/check", body))
        return GuardrailCheckBatchResult(results=[GuardrailVerdict._from_dict(r) for r in data["results"]], usage=GuardrailCheckUsage._from_dict(data["usage"]))
