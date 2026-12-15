"""Thin httpx wrapper: bearer auth, JSON in/out, the {success,data} /
{success,error} envelope unwrapped into a return value or a raised
LiyaEngineAPIError, and retry-with-backoff on 429/5xx (not on 4xx, which
are the caller's own mistake and won't succeed on retry).
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, Iterator, Optional

import httpx

from .errors import LiyaEngineAPIError, LiyaEngineNetworkError

_DEFAULT_TIMEOUT_S = 30.0
_DEFAULT_MAX_RETRIES = 2
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class HttpClient:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        timeout_s: float = _DEFAULT_TIMEOUT_S,
        max_retries: int = _DEFAULT_MAX_RETRIES,
        client: Optional[httpx.Client] = None,
    ) -> None:
        self._max_retries = max_retries
        self._client = client or httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=timeout_s,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )

    def _request_envelope(
        self,
        method: str,
        path: str,
        json_body: Optional[Dict[str, Any]] = None,
        *,
        timeout_s: Optional[float] = None,
        max_retries: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Shared fetch/retry/error-envelope core — returns the parsed body
        as-is (past the success check), not unwrapped to just `data`. Almost
        every endpoint wants `request()` below instead."""
        last_error: Optional[BaseException] = None
        retries = self._max_retries if max_retries is None else max_retries
        request_kwargs: Dict[str, Any] = {"json": json_body}
        if timeout_s is not None:
            request_kwargs["timeout"] = timeout_s

        for attempt in range(retries + 1):
            try:
                response = self._client.request(method, path, **request_kwargs)
            except httpx.TimeoutException as exc:
                last_error = LiyaEngineNetworkError(f"Request timed out: {exc}", exc)
                if attempt >= retries:
                    raise last_error from exc
                time.sleep(2**attempt * 0.25)
                continue
            except httpx.RequestError as exc:
                last_error = LiyaEngineNetworkError(f"Network request failed: {exc}", exc)
                if attempt >= retries:
                    raise last_error from exc
                time.sleep(2**attempt * 0.25)
                continue

            if response.status_code in _RETRYABLE_STATUS and attempt < retries:
                time.sleep(2**attempt * 0.25)
                continue

            try:
                payload: Dict[str, Any] = response.json()
            except ValueError as exc:
                raise LiyaEngineNetworkError(
                    f"Invalid JSON response (status {response.status_code})", exc
                ) from exc

            if not payload.get("success"):
                error = payload.get("error", {})
                raise LiyaEngineAPIError(
                    response.status_code,
                    error.get("code", "UNKNOWN_ERROR"),
                    error.get("message", "Unknown error"),
                    error.get("details"),
                )
            return payload

        if last_error is not None:
            raise last_error
        raise LiyaEngineNetworkError("Request failed")

    def request(
        self,
        method: str,
        path: str,
        json_body: Optional[Dict[str, Any]] = None,
        *,
        timeout_s: Optional[float] = None,
        max_retries: Optional[int] = None,
    ) -> Any:
        return self._request_envelope(method, path, json_body, timeout_s=timeout_s, max_retries=max_retries).get("data")

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def get_binary(self, path: str) -> "tuple[bytes, str, Optional[str]]":
        """GET for an endpoint that returns a file, not JSON (a kept document): (bytes, content type, file name or None).

        Same auth and error handling as every other call: a failure arrives as the usual JSON error envelope and raises
        LiyaEngineAPIError. Not retried on 4xx."""
        try:
            response = self._client.request("GET", path)
        except httpx.TimeoutException as exc:
            raise LiyaEngineNetworkError(f"Request timed out: {exc}", exc) from exc
        except httpx.RequestError as exc:
            raise LiyaEngineNetworkError(f"Network request failed: {exc}", exc) from exc
        if response.status_code >= 400:
            try:
                payload: Dict[str, Any] = response.json()
            except ValueError:
                payload = {}
            error = payload.get("error", {}) if isinstance(payload, dict) else {}
            raise LiyaEngineAPIError(
                response.status_code, error.get("code", "DOWNLOAD_FAILED"),
                error.get("message", f"Download failed with status {response.status_code}"), error.get("details"),
            )
        disposition = response.headers.get("content-disposition", "")
        match = re.search(r'filename="?([^";]+)"?', disposition, re.IGNORECASE)
        return response.content, response.headers.get("content-type", "application/octet-stream"), (match.group(1) if match else None)

    def get_envelope(self, path: str) -> Dict[str, Any]:
        """GET returning the parsed body as-is, for the rare read whose envelope
        carries top-level siblings beyond {success, data} — today GET
        /v1/traces, whose `pagination` and `sort` sit beside `data`."""
        return self._request_envelope("GET", path)

    def post(self, path: str, json_body: Optional[Dict[str, Any]] = None) -> Any:
        return self.request("POST", path, json_body)

    def patch(self, path: str, json_body: Optional[Dict[str, Any]] = None) -> Any:
        return self.request("PATCH", path, json_body)

    def put(self, path: str, json_body: Optional[Dict[str, Any]] = None) -> Any:
        return self.request("PUT", path, json_body)

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)

    def post_envelope(self, path: str, json_body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """For the rare endpoint whose envelope has extra top-level sibling
        fields beyond {success, data} (today: only POST /v1/run, which also
        returns sibling metadata/usage) — returns the parsed body as-is,
        past the standard success/error check, instead of unwrapping to
        just `data`."""
        return self._request_envelope("POST", path, json_body)

    def post_long_running(self, path: str, json_body: Optional[Dict[str, Any]], timeout_s: float) -> Any:
        """For a POST whose own request body already carries a wait budget
        (today: only the eval release-gate check, max_wait_seconds up to
        280s) — a caller-supplied timeout instead of the client's 30s
        default, and no retries: retrying would trigger a second real eval
        run, not safely redo an idempotent request."""
        return self.request("POST", path, json_body, timeout_s=timeout_s, max_retries=0)

    def stream(self, path: str, json_body: Optional[Dict[str, Any]] = None) -> Iterator[Dict[str, Any]]:
        """Streams POST {path} as server-sent events, yielding each parsed
        `data: {...}` frame in order. No retries — a stream is a single
        long-lived attempt, not a single request with a bounded response the
        usual retry-with-backoff logic can safely redo. No timeout override
        either: this is a token-by-token stream of unbounded duration, not a
        single request racing a fixed deadline (the client's configured
        timeout_s still applies to the initial connection).

        A rejection *before* the stream opens (missing field, plan gate)
        arrives as a normal {success:false,error} JSON body over a non-2xx
        status — raised as a LiyaEngineAPIError, exactly like request().
        Once the stream has opened, every subsequent failure arrives in-band
        as a frame with the caller's own `type` field (e.g. "error") — this
        method has no opinion on frame shape; callers discriminate by
        whatever `type` values that specific endpoint documents.
        """
        with self._client.stream("POST", path, json=json_body) as response:
            content_type = response.headers.get("content-type", "")
            if "text/event-stream" not in content_type:
                response.read()
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise LiyaEngineNetworkError(
                        f"Invalid JSON response (status {response.status_code})", exc
                    ) from exc
                if payload.get("success") is False:
                    error = payload.get("error", {})
                    raise LiyaEngineAPIError(
                        response.status_code,
                        error.get("code", "UNKNOWN_ERROR"),
                        error.get("message", "Unknown error"),
                        error.get("details"),
                    )
                raise LiyaEngineNetworkError(f"Unexpected non-streaming response (status {response.status_code})")

            for line in response.iter_lines():
                if not line or not line.startswith("data: "):
                    continue
                yield json.loads(line[len("data: ") :])

    def close(self) -> None:
        self._client.close()
