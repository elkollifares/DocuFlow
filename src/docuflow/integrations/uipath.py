from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from docuflow.config import Settings

LOGGER = logging.getLogger(__name__)


class UiPathError(RuntimeError):
    pass


class UiPathOperationFailed(UiPathError):
    pass


class UiPathTimeout(UiPathError):
    pass


@dataclass
class Token:
    access_token: str
    expires_at: float


class UiPathClient:
    """Document Understanding Framework API client using OAuth 2.0 client credentials.

    Routes are limited to paths published in UiPath's DU and IXP API guides. The
    tenant's Discovery API remains the authority for model IDs and capabilities.
    """

    TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}

    def __init__(self, settings: Settings, client: httpx.Client | None = None):
        self.settings = settings
        self.client = client or httpx.Client(timeout=httpx.Timeout(60, connect=15))
        self._token: Token | None = None
        cloud = settings.uipath_cloud_url.rstrip("/")
        org = quote(settings.uipath_organization or "", safe="")
        tenant = quote(settings.uipath_tenant or "", safe="")
        self.token_url = f"{cloud}/identity_/connect/token"
        self.framework_url = f"{cloud}/{org}/{tenant}/du_/api/framework"

    @retry(
        retry=retry_if_exception_type((httpx.TransportError, UiPathError)),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
        reraise=True,
    )
    def _send(
        self, method: str, url: str, *, authenticated: bool = True, **kwargs: Any
    ) -> dict:
        headers = kwargs.pop("headers", {})
        if authenticated:
            headers["Authorization"] = f"Bearer {self.access_token()}"
        headers.setdefault("Accept", "application/json")
        response = self.client.request(method, url, headers=headers, **kwargs)
        if response.status_code in self.TRANSIENT_STATUS:
            raise UiPathError(f"Transient UiPath response {response.status_code}")
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            body = response.text[:1000]
            raise UiPathError(f"UiPath response {response.status_code}: {body}") from exc
        if not response.content:
            return {}
        try:
            return response.json()
        except ValueError as exc:
            raise UiPathError("UiPath returned a non-JSON response") from exc

    def access_token(self) -> str:
        now = time.monotonic()
        if self._token and self._token.expires_at > now + 30:
            return self._token.access_token
        secret = self.settings.uipath_client_secret
        payload = {
            "grant_type": "client_credentials",
            "client_id": self.settings.uipath_client_id or "",
            "client_secret": secret.get_secret_value() if secret else "",
            "scope": self.settings.uipath_scopes,
        }
        result = self._send(
            "POST",
            self.token_url,
            authenticated=False,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            self._token = Token(
                result["access_token"], now + float(result.get("expires_in", 3600))
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise UiPathError("OAuth response did not contain a valid access token") from exc
        return self._token.access_token

    def get_extractors_list(self) -> dict:
        project_id = quote(self.settings.uipath_project_id, safe="")

        return self._send(
            "GET",
            f"{self.framework_url}/projects/{project_id}/extractors",
            params={"api-version": self.settings.uipath_api_version},
        )

    def extract_data(self, extractor_id: str, document_id: str) -> dict:
        """Run synchronous extraction for an already-digitized document."""
        project_id = quote(self.settings.uipath_project_id, safe="")
        extractor = quote(extractor_id, safe="")

        return self._send(
            "POST",
            f"{self.framework_url}/projects/{project_id}/extractors/{extractor}/extraction",
            params={"api-version": self.settings.uipath_api_version},
            json={"documentId": document_id},
        )

    def discover_projects(self, api_version: str | None = None) -> dict:
        return self._send(
            "GET",
            f"{self.framework_url}/projects",
            params={"api-version": api_version or self.settings.uipath_api_version},
        )

    def digitize(self, path: Path, *, api_version: str) -> str:
        project_id = quote(self.settings.uipath_project_id, safe="")
        url = f"{self.framework_url}/projects/{project_id}/digitization/start"
        with path.open("rb") as stream:
            result = self._send(
                "POST",
                url,
                params={"api-version": api_version},
                files={"file": (path.name, stream, "application/pdf")},
            )
        try:
            return str(result["documentId"])
        except KeyError as exc:
            raise UiPathError("Digitization response did not contain documentId") from exc

    def digitization_result(self, document_id: str, *, api_version: str) -> dict:
        project_id = quote(self.settings.uipath_project_id, safe="")
        doc = quote(document_id, safe="")
        return self._send(
            "GET",
            f"{self.framework_url}/projects/{project_id}/digitization/result/{doc}",
            params={"api-version": api_version},
        )

    def classify(self, document_id: str) -> dict:
        project_id = quote(self.settings.uipath_project_id, safe="")
        body = {"documentId": document_id}
        if self.settings.uipath_project_type == "modern":
            tag = quote(self.settings.uipath_project_tag, safe="")
            route = f"projects/{project_id}/{tag}/classification"
        else:
            classifier = quote(self.settings.uipath_classifier_id, safe="")
            route = f"projects/{project_id}/classifiers/{classifier}/classification"
        return self._send(
            "POST",
            f"{self.framework_url}/{route}",
            params={"api-version": self.settings.uipath_api_version},
            json=body,
        )

    def start_extraction(self, document_id: str, document_type_id: str) -> str:
        project_id = quote(self.settings.uipath_project_id, safe="")
        document_type = quote(document_type_id, safe="")
        if self.settings.uipath_project_type in {"modern", "ixp"}:
            tag = quote(self.settings.uipath_project_tag, safe="")
            route = (
                f"projects/{project_id}/{tag}/document-types/{document_type}/extraction/start"
            )
            version = (
                self.settings.uipath_ixp_api_version
                if self.settings.uipath_project_type == "ixp"
                else self.settings.uipath_api_version
            )
        else:
            route = f"projects/{project_id}/extractors/{document_type}/extraction/start"
            version = self.settings.uipath_api_version
        result = self._send(
            "POST",
            f"{self.framework_url}/{route}",
            params={"api-version": version},
            json={"documentId": document_id},
        )
        try:
            return str(result["operationId"])
        except KeyError as exc:
            raise UiPathError("Extraction response did not contain operationId") from exc

    def extraction_result(self, operation_id: str, document_type_id: str) -> dict:
        project_id = quote(self.settings.uipath_project_id, safe="")
        operation = quote(operation_id, safe="")
        document_type = quote(document_type_id, safe="")
        if self.settings.uipath_project_type in {"modern", "ixp"}:
            tag = quote(self.settings.uipath_project_tag, safe="")
            route = (
                f"projects/{project_id}/{tag}/document-types/{document_type}"
                f"/extraction/result/{operation}"
            )
            version = (
                self.settings.uipath_ixp_api_version
                if self.settings.uipath_project_type == "ixp"
                else self.settings.uipath_api_version
            )
        else:
            route = (
                f"projects/{project_id}/extractors/{document_type}"
                f"/extraction/result/{operation}"
            )
            version = self.settings.uipath_api_version
        return self._send(
            "GET",
            f"{self.framework_url}/{route}",
            params={"api-version": version},
        )

    def poll(self, getter: Any) -> dict:
        deadline = time.monotonic() + self.settings.uipath_poll_timeout_seconds
        while time.monotonic() < deadline:
            result = getter()
            status = str(result.get("status", "Succeeded")).lower()
            if status == "succeeded":
                return result
            if status == "failed":
                error = result.get("error", {})
                raise UiPathOperationFailed(str(error.get("message", error or "operation failed")))
            if status not in {"notstarted", "running", "pending"}:
                raise UiPathOperationFailed(f"Unknown UiPath operation status: {status}")
            time.sleep(self.settings.uipath_poll_interval_seconds)
        raise UiPathTimeout("UiPath operation exceeded the configured polling timeout")


def first_classification(result: dict) -> tuple[str, float]:
    items = result.get("classificationResults") or result.get("result", {}).get(
        "classificationResults", []
    )
    if not items:
        return "unknown", 0.0
    best = max(items, key=lambda item: float(item.get("confidence", 0)))
    return str(best.get("documentTypeId") or "unknown"), float(best.get("confidence", 0))


def extraction_fields(result: dict) -> dict[str, tuple[Any, float]]:
    """Normalize simple UiPath extraction fields using stable field IDs.

    DU V1 responses use lower camel case, while some synchronous and IXP
    responses use Pascal case. Supporting both keeps mapping independent of
    response serialization without falling back to mutable display names.
    """

    payload = result.get("result", result)
    extraction = payload.get("extractionResult") or payload.get("ExtractionResult") or payload
    results_document = (
        extraction.get("resultsDocument") or extraction.get("ResultsDocument") or extraction
    )
    fields = results_document.get("fields") or results_document.get("Fields") or []

    normalized: dict[str, tuple[Any, float]] = {}

    for field in fields:
        if not isinstance(field, dict):
            continue

        field_id = field.get("fieldId") or field.get("FieldId")

        if not field_id:
            continue

        values = field.get("values") or field.get("Values") or []
        is_missing = field.get("isMissing", field.get("IsMissing", False))

        if is_missing or not values:
            normalized[str(field_id)] = (None, 0.0)
            continue

        first_value = values[0]
        if not isinstance(first_value, dict):
            normalized[str(field_id)] = (None, 0.0)
            continue

        value = first_value.get("value", first_value.get("Value"))
        confidence = float(
            first_value.get("confidence", first_value.get("Confidence", 0)) or 0
        )

        normalized[str(field_id)] = (value, confidence)

    return normalized
