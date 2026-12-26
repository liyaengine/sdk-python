from __future__ import annotations

from typing import Optional

import httpx

from ._http import HttpClient
from .resources.agents import AgentsResource
from .resources.collections import CollectionsResource
from .resources.workflows import WorkflowsResource
from .resources.evaluations import EvaluationsResource
from .resources.domains import DomainsResource, IntentsResource
from .resources.documents import DocumentsResource
from .resources.files import FilesResource
from .resources.guardrail_policies import GuardrailPoliciesResource
from .resources.guardrail_templates import GuardrailTemplatesResource
from .resources.guardrails import GuardrailsResource
from .resources.retrieval_profiles import RetrievalProfilesResource
from .resources.data_sources import DataSourcesResource
from .resources.prompts import PromptsResource
from .resources.traces import TracesResource
from .resources.gaps import GapsResource
from .resources.corrections import CorrectionsResource
from .resources.healing import HealingResource
from .resources.memory import MemoryResource

_DEFAULT_BASE_URL = "https://api.liyaengine.ai"


class LiyaEngine:
    """Client for the Liya Engine public API.

    Example:
        >>> client = LiyaEngine(api_key="liya_...")
        >>> collection = client.collections.create(
        ...     slug="contracts", label="Contracts", domain_keys=["legal-ops"]
        ... )
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = _DEFAULT_BASE_URL,
        timeout_s: float = 30.0,
        max_retries: int = 2,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        if not api_key:
            raise ValueError("LiyaEngine: api_key is required.")

        self._http = HttpClient(
            api_key=api_key,
            base_url=base_url,
            timeout_s=timeout_s,
            max_retries=max_retries,
            client=http_client,
        )
        self.collections = CollectionsResource(self._http)
        self.agents = AgentsResource(self._http)
        self.workflows = WorkflowsResource(self._http)
        self.evaluations = EvaluationsResource(self._http)
        self.domains = DomainsResource(self._http)
        self.intents = IntentsResource(self._http)
        self.documents = DocumentsResource(self._http)
        self.files = FilesResource(self._http)
        self.guardrail_policies = GuardrailPoliciesResource(self._http)
        self.guardrail_templates = GuardrailTemplatesResource(self._http)
        self.guardrails = GuardrailsResource(self._http)
        self.retrieval_profiles = RetrievalProfilesResource(self._http)
        self.data_sources = DataSourcesResource(self._http)
        self.prompts = PromptsResource(self._http)
        self.traces = TracesResource(self._http)
        self.gaps = GapsResource(self._http)
        self.corrections = CorrectionsResource(self._http)
        self.healing = HealingResource(self._http)
        self.memory = MemoryResource(self._http)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "LiyaEngine":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
