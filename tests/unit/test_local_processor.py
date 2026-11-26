from docuflow.models import DocumentType
from docuflow.services.local_processor import LocalDocumentProcessor


def test_classifies_and_extracts_invoice() -> None:
    processor = LocalDocumentProcessor()
    result = processor.process(
        """INVOICE
        Invoice Number: INV-42
        Invoice Date: 2026-11-15
        Bill To: Acme Corp
        Subtotal: $100.00
        Tax: $13.00
        Amount Due: USD $113.00"""
    )
    assert result.document_type == DocumentType.INVOICE
    assert result.fields["invoice_number"].value == "INV-42"
    assert result.fields["date"].value == "2026-11-15"
    assert result.fields["customer_name"].value == "Acme Corp"
    assert result.fields["amount"].value == 113.0
    assert result.fields["tax"].value == 13.0
    assert result.fields["currency"].value == "USD"


def test_unknown_document_has_low_confidence() -> None:
    document_type, confidence = LocalDocumentProcessor().classify("unstructured words")
    assert document_type == DocumentType.UNKNOWN
    assert confidence < 0.65
