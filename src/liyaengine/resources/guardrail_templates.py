"""Guardrail templates — a starting point for one industry (general, financial
services, healthcare) and one audience (customer or staff).

Previewing a template saves nothing: it returns the settings and what they
would change. Create a policy from ``preview.config`` to apply it, then
``guardrail_policies.attach()`` it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, cast
from urllib.parse import quote

from .._http import HttpClient


@dataclass(frozen=True)
class GuardrailTemplate:
    id: str
    # "general", "financial_services" or "healthcare".
    industry: str
    # "customer" or "staff". Members and patients are "customer": the person on the other end is the public.
    audience: str
    name: str
    description: str
    # Each setting the template wants, as a person would read it: {"id", "label", "value"}.
    settings: List[Dict[str, str]]
    # Topics the template adds to a policy's blocked list.
    topics: List[str]
    # A suggested reply for blocked requests, when the template has one.
    reply_hint: Optional[str]
    # Workspace-wide settings it recommends but cannot change itself, e.g. "redact_healthcare_identifiers".
    workspace_settings: List[str]

    @classmethod
    def _from_dict(cls, d: Dict[str, Any]) -> "GuardrailTemplate":
        return cls(
            id=d["id"], industry=d["industry"], audience=d["audience"], name=d["name"], description=d["description"],
            settings=list(d.get("settings") or []), topics=list(d.get("topics") or []), reply_hint=d.get("reply_hint"),
            workspace_settings=list(d.get("workspace_settings") or []),
        )


@dataclass(frozen=True)
class GuardrailTemplatePreview:
    template_id: str
    # The settings with the template applied: pass it as ``config`` to ``guardrail_policies.create()``.
    config: Dict[str, Any]
    # What applying the template changes, setting by setting: {"id", "label", "from", "to"}.
    changes: List[Dict[str, str]]
    # How many of the template's settings the starting config already had.
    already_set: int
    topics_added: List[str]
    topics_already_blocked: List[str]

    @classmethod
    def _from_dict(cls, d: Dict[str, Any]) -> "GuardrailTemplatePreview":
        return cls(
            template_id=d["template_id"], config=d.get("config") or {}, changes=list(d.get("changes") or []),
            already_set=int(d.get("already_set") or 0), topics_added=list(d.get("topics_added") or []),
            topics_already_blocked=list(d.get("topics_already_blocked") or []),
        )


class GuardrailTemplatesResource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> List[GuardrailTemplate]:
        data = cast(Dict[str, Any], self._http.get("/v1/guardrail-templates"))
        return [GuardrailTemplate._from_dict(t) for t in data["templates"]]

    def preview(self, template_id: str, *, config: Optional[Dict[str, Any]] = None) -> GuardrailTemplatePreview:
        """What the template would change. Pass an existing policy's ``config`` to preview against it;
        omit it to preview against the defaults."""
        data = cast(Dict[str, Any], self._http.post(f"/v1/guardrail-templates/{quote(template_id)}/preview", {"config": config or {}}))
        return GuardrailTemplatePreview._from_dict(data["preview"])
