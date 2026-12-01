import pytest

from docuflow.database import DocumentRepository
from docuflow.models import ProcessingStatus
from docuflow.services.pipeline import DocumentPipeline


@pytest.mark.integration
def test_pipeline_persists_and_exports(test_settings, invoice_pdf) -> None:
    repository = DocumentRepository(test_settings.database_path)
    result = DocumentPipeline(test_settings, repository).process("invoice.pdf", invoice_pdf)
    assert result.status == ProcessingStatus.COMPLETED
    assert result.fields["invoice_number"].value == "INV-1001"
    assert repository.get(result.id) is not None
    assert (test_settings.output_dir / f"{result.id}.json").exists()
    assert (test_settings.output_dir / f"{result.id}.csv").exists()


@pytest.mark.integration
def test_duplicate_is_not_reprocessed(test_settings, invoice_pdf) -> None:
    pipeline = DocumentPipeline(test_settings, DocumentRepository(test_settings.database_path))
    original = pipeline.process("one.pdf", invoice_pdf)
    duplicate = pipeline.process("two.pdf", invoice_pdf)
    assert duplicate.status == ProcessingStatus.DUPLICATE
    assert duplicate.duplicate_of == original.id


@pytest.mark.integration
def test_invalid_pdf_is_recorded(test_settings) -> None:
    pipeline = DocumentPipeline(test_settings, DocumentRepository(test_settings.database_path))
    result = pipeline.process("bad.pdf", b"%PDF-not-really-a-pdf")
    assert result.status == ProcessingStatus.INVALID
    assert result.error


class FakeUiPath:
    def __init__(self):
        self.calls = []

    def digitize(self, path, *, api_version):
        assert path.read_bytes().startswith(b"%PDF-")
        assert api_version == "1"
        self.calls.append("digitize")
        return "document-id"

    def digitization_result(self, document_id, *, api_version):
        assert api_version == "1"
        self.calls.append("digitization_result")
        return {"status": "Succeeded", "documentId": document_id}

    def extract_data(self, extractor_id, document_id):
        assert (extractor_id, document_id) == ("invoices", "document-id")
        self.calls.append("extract_data")
        return {
            "extractionResult": {
                "ResultsDocument": {
                    "Fields": [
                        self._field("invoice-no", "INV-9"),
                        self._field("date", "2026-11-15"),
                        self._field("billing-name", "Acme"),
                        self._field("total", 10.0),
                        self._field("tax", 1.3),
                        self._field("currency", "CAD"),
                    ]
                }
            }
        }

    def poll(self, getter):
        return getter()

    @staticmethod
    def _field(field_id, value):
        return {
            "FieldId": field_id,
            "IsMissing": False,
            "Values": [{"Value": value, "Confidence": 0.99}],
        }


@pytest.mark.integration
def test_cloud_pipeline_contract(test_settings, invoice_pdf) -> None:
    settings = test_settings.model_copy(
        update={
            "processing_mode": "uipath",
            "uipath_organization": "org",
            "uipath_tenant": "tenant",
            "uipath_client_id": "id",
            "uipath_client_secret": "secret",
            "uipath_extractor_id": "invoices",
        }
    )
    repository = DocumentRepository(settings.database_path)
    client = FakeUiPath()
    result = DocumentPipeline(settings, repository, client).process(
        "invoice.pdf", invoice_pdf
    )
    assert result.status == ProcessingStatus.COMPLETED
    assert result.provider_document_id == "document-id"
    assert result.provider_operation_id is None
    assert result.metadata["fallback"] is False
    assert result.metadata["extractor_id"] == "invoices"
    assert result.fields["invoice_number"].value == "INV-9"
    assert client.calls == ["digitize", "digitization_result", "extract_data"]
    assert repository.export_rows()[0]["id"] == result.id
