import pytest
from fastapi.testclient import TestClient

from docuflow.api.app import create_app


@pytest.mark.functional
def test_process_and_retrieve_document(test_settings, invoice_pdf) -> None:
    client = TestClient(create_app(test_settings))
    response = client.post(
        "/v1/documents/process",
        files={"file": ("invoice.pdf", invoice_pdf, "application/pdf")},
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["processing_mode"] == "local"
    assert payload["metadata"]["fallback"] is True
    retrieved = client.get(f"/v1/documents/{payload['id']}")
    assert retrieved.status_code == 200
    assert retrieved.json()["sha256"] == payload["sha256"]


@pytest.mark.functional
def test_rejects_non_pdf(test_settings) -> None:
    client = TestClient(create_app(test_settings))
    response = client.post(
        "/v1/documents/process", files={"file": ("bad.txt", b"hello", "text/plain")}
    )
    assert response.status_code == 415


@pytest.mark.functional
def test_operations_and_human_validation(test_settings, invoice_pdf) -> None:
    # Raise the threshold to force the otherwise complete invoice into review.
    settings = test_settings.model_copy(update={"confidence_threshold": 0.99})
    client = TestClient(create_app(settings))
    assert client.get("/health").json() == {
        "status": "ok",
        "environment": "testing",
        "processing_mode": "local",
        "cloud_configured": False,
    }
    created = client.post(
        "/v1/documents/process",
        files={"file": ("invoice.pdf", invoice_pdf, "application/pdf")},
    ).json()
    assert created["status"] == "needs_review"
    response = client.put(
        f"/v1/documents/{created['id']}/validation",
        json={
            "reviewer": "reviewer@example.com",
            "fields": {
                "date": "2026-11-15",
                "customer_name": "Northwind Analytics Inc.",
                "amount": 113.0,
                "currency": "USD",
                "purchase_order": "PO-77",
            },
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "validated"
    assert response.json()["fields"]["purchase_order"]["source"] == "human_validation"
    assert len(client.get("/v1/documents?limit=10").json()) == 1
    assert client.get("/v1/documents/not-found").status_code == 404


@pytest.mark.functional
def test_rejects_bad_pdf_signature(test_settings) -> None:
    client = TestClient(create_app(test_settings))
    response = client.post(
        "/v1/documents/process",
        files={"file": ("bad.pdf", b"not a pdf", "application/pdf")},
    )
    assert response.status_code == 422


@pytest.mark.functional
def test_imports_studio_web_result_idempotently(test_settings) -> None:
    client = TestClient(create_app(test_settings))
    payload = {
        "filename": "cloud-invoice.pdf",
        "document_type": "invoice",
        "classification_confidence": 0.99,
        "provider_document_id": "du-document-id",
        "reviewer": "action-center@example.com",
        "fields": {
            "invoice_number": {
                "value": "INV-CLOUD",
                "confidence": 1.0,
                "source": "uipath",
                "needs_review": False,
            },
            "date": {"value": "2026-11-26", "confidence": 1.0, "source": "uipath"},
            "customer_name": {"value": "Acme", "confidence": 1.0, "source": "uipath"},
            "amount": {"value": 100.0, "confidence": 1.0, "source": "uipath"},
            "tax": {"value": 13.0, "confidence": 1.0, "source": "uipath"},
            "currency": {"value": "CAD", "confidence": 1.0, "source": "uipath"},
        },
    }
    first = client.post("/v1/documents/import", json=payload)
    second = client.post("/v1/documents/import", json=payload)
    assert first.status_code == 201
    assert first.json()["status"] == "validated"
    assert first.json()["processing_mode"] == "uipath_studio_web"
    assert second.json()["status"] == "duplicate"
    assert second.json()["duplicate_of"] == first.json()["id"]
