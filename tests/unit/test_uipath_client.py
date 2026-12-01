from __future__ import annotations

import json

import httpx
import pytest

from docuflow.config import Settings
from docuflow.integrations.uipath import (
    UiPathClient,
    UiPathOperationFailed,
    extraction_fields,
    first_classification,
)


def cloud_settings(tmp_path) -> Settings:
    return Settings(
        environment="testing",
        processing_mode="uipath",
        database_path=tmp_path / "db.sqlite",
        output_dir=tmp_path / "out",
        uipath_organization="example-org",
        uipath_tenant="example-tenant",
        uipath_client_id="client-id",
        uipath_client_secret="client-secret",
        uipath_extractor_id="invoices",
    )


def test_oauth_and_discovery_use_documented_routes(tmp_path) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/identity_/connect/token"):
            return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})
        return httpx.Response(200, json={"projects": []})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    service = UiPathClient(cloud_settings(tmp_path), client)
    assert service.discover_projects() == {"projects": []}
    assert requests[0].url.path == "/identity_/connect/token"
    assert requests[1].url.path.endswith(
        "/example-org/example-tenant/du_/api/framework/projects"
    )
    assert requests[1].headers["Authorization"] == "Bearer token"


def test_classification_normalization() -> None:
    classification = {
        "classificationResults": [
            {"documentTypeId": "receipts", "confidence": 0.6},
            {"documentTypeId": "invoices", "confidence": 0.92},
        ]
    }
    assert first_classification(classification) == ("invoices", 0.92)


def test_extraction_fields_supports_camel_case_v1_response() -> None:
    result = {
        "status": "Succeeded",
        "result": {
            "extractionResult": {
                "resultsDocument": {
                    "fields": [
                        {
                            "fieldId": "invoice-no",
                            "isMissing": False,
                            "values": [{"value": "INV-1", "confidence": 0.98}],
                        },
                        {"fieldId": "tax", "isMissing": True, "values": []},
                    ]
                }
            }
        },
    }

    assert extraction_fields(result) == {
        "invoice-no": ("INV-1", 0.98),
        "tax": (None, 0.0),
    }


def test_extraction_fields_supports_pascal_case_v1_response() -> None:
    result = {
        "extractionResult": {
            "ResultsDocument": {
                "Fields": [
                    {
                        "FieldId": "invoice-no",
                        "IsMissing": False,
                        "Values": [{"Value": "INV-2", "Confidence": 0.97}],
                    },
                    {"FieldId": "tax", "IsMissing": True, "Values": []},
                ]
            }
        }
    }

    assert extraction_fields(result) == {
        "invoice-no": ("INV-2", 0.97),
        "tax": (None, 0.0),
    }


def test_ixp_extraction_uses_tagged_v2_route(tmp_path) -> None:
    settings = cloud_settings(tmp_path).model_copy(
        update={
            "uipath_project_type": "ixp",
            "uipath_project_id": "project",
            "uipath_project_tag": "Production",
            "uipath_ixp_document_type_id": "doctype",
        }
    )
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/connect/token"):
            return httpx.Response(200, json={"access_token": "token"})
        return httpx.Response(200, json={"operationId": "operation"})

    service = UiPathClient(settings, httpx.Client(transport=httpx.MockTransport(handler)))
    assert service.start_extraction("document", "doctype") == "operation"
    request = seen[-1]
    assert request.url.path.endswith(
        "/projects/project/Production/document-types/doctype/extraction/start"
    )
    assert request.url.params["api-version"] == "2"
    assert json.loads(request.content) == {"documentId": "document"}


def test_complete_predefined_api_sequence(tmp_path) -> None:
    settings = cloud_settings(tmp_path).model_copy(
        update={"uipath_project_id": "project", "uipath_poll_interval_seconds": 0.001}
    )
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        seen.append(request)
        if path.endswith("/connect/token"):
            return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})
        if path.endswith("/digitization/start"):
            return httpx.Response(200, json={"documentId": "document"})
        if "/digitization/result/" in path:
            return httpx.Response(200, json={"status": "Succeeded"})
        if path.endswith("/extractors/invoices/extraction"):
            return httpx.Response(200, json={"extractionResult": {}})
        raise AssertionError(path)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    service = UiPathClient(settings, client)
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"%PDF-test")
    assert service.digitize(pdf, api_version="1") == "document"
    assert service.poll(lambda: service.digitization_result("document", api_version="1"))[
        "status"
    ] == "Succeeded"
    assert service.extract_data("invoices", "document") == {"extractionResult": {}}
    extraction_request = next(
        request
        for request in seen
        if request.url.path.endswith("/extractors/invoices/extraction")
    )
    assert extraction_request.url.params["api-version"] == "1"
    assert json.loads(extraction_request.content) == {"documentId": "document"}
    assert sum(request.url.path.endswith("/connect/token") for request in seen) == 1


def test_poll_reports_provider_failure(tmp_path) -> None:
    service = UiPathClient(
        cloud_settings(tmp_path), httpx.Client(transport=httpx.MockTransport(lambda _: None))
    )
    with pytest.raises(UiPathOperationFailed, match="bad document"):
        service.poll(
            lambda: {"status": "Failed", "error": {"message": "bad document"}}
        )
