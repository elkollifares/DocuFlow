from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from dateutil import parser as date_parser

from docuflow.models import DocumentType, FieldResult


@dataclass(frozen=True)
class LocalResult:
    document_type: DocumentType
    classification_confidence: float
    fields: dict[str, FieldResult]


class LocalDocumentProcessor:
    """Deterministic fallback for development; it is not a UiPath model substitute."""

    LABELS = {
        DocumentType.INVOICE: ("invoice", "invoice number", "bill to", "amount due"),
        DocumentType.RECEIPT: ("receipt", "thank you", "cash", "change"),
        DocumentType.FORM: ("form", "applicant", "signature", "date of birth"),
    }
    CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY"}

    def classify(self, text: str) -> tuple[DocumentType, float]:
        lowered = text.lower()
        scores = {
            document_type: sum(keyword in lowered for keyword in keywords)
            for document_type, keywords in self.LABELS.items()
        }
        document_type, hits = max(scores.items(), key=lambda item: item[1])
        if hits == 0:
            return DocumentType.UNKNOWN, 0.25
        return document_type, min(0.55 + hits * 0.11, 0.99)

    @staticmethod
    def _match(text: str, patterns: list[str]) -> tuple[str | None, float]:
        for index, pattern in enumerate(patterns):
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if match:
                return match.group(1).strip(), max(0.70, 0.94 - index * 0.06)
        return None, 0.0

    def extract(self, text: str) -> dict[str, FieldResult]:
        invoice_number, invoice_conf = self._match(
            text,
            [
                r"invoice\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/]+)",
                r"(?:reference|ref\.?)[\s#:]*([A-Z0-9][A-Z0-9\-/]+)",
            ],
        )
        date_value, date_conf = self._match(
            text,
            [
                r"(?:invoice\s+date|date)\s*[:\-]?\s*([A-Za-z0-9, /\-.]+)",
                r"\b(\d{4}-\d{2}-\d{2})\b",
            ],
        )
        if date_value:
            try:
                date_value = date_parser.parse(date_value, fuzzy=True).date().isoformat()
            except (ValueError, OverflowError):
                date_conf = 0.40

        customer, customer_conf = self._match(
            text,
            [
                r"(?:customer|bill\s+to|sold\s+to)\s*[:\-]?\s*([^\n]+)",
                r"(?:name)\s*[:\-]\s*([^\n]+)",
            ],
        )
        total, total_conf = self._match(
            text,
            [
                r"^\s*(?:grand\s+total|amount\s+due|total)\s*[:\-]?\s*(?:USD|CAD|EUR|GBP)?\s*[$€£¥]?\s*([\d,]+\.\d{2})",
                r"[$€£¥]\s*([\d,]+\.\d{2})",
            ],
        )
        tax, tax_conf = self._match(
            text,
            [r"(?:tax|vat|gst|hst)\s*[:\-]?\s*[$€£¥]?\s*([\d,]+\.\d{2})"],
        )
        currency, currency_conf = self._match(
            text, [r"\b(USD|CAD|EUR|GBP|JPY|AUD|CHF)\b"]
        )
        if not currency:
            for symbol, code in self.CURRENCY_SYMBOLS.items():
                if symbol in text:
                    currency, currency_conf = code, 0.78
                    break

        fields = {
            "invoice_number": self._field(invoice_number, invoice_conf),
            "date": self._field(date_value, date_conf),
            "customer_name": self._field(customer, customer_conf),
            "amount": self._number_field(total, total_conf),
            "tax": self._number_field(tax, tax_conf),
            "currency": self._field(currency, currency_conf),
        }
        return fields

    @staticmethod
    def _field(value: str | None, confidence: float) -> FieldResult:
        return FieldResult(value=value, confidence=confidence, source="local_regex")

    @staticmethod
    def _number_field(value: str | None, confidence: float) -> FieldResult:
        if value is None:
            return FieldResult(value=None, confidence=0, source="local_regex")
        try:
            number = float(Decimal(value.replace(",", "")))
        except InvalidOperation:
            return FieldResult(value=value, confidence=0.30, source="local_regex")
        return FieldResult(value=number, confidence=confidence, source="local_regex")

    def process(self, text: str) -> LocalResult:
        document_type, confidence = self.classify(text)
        return LocalResult(document_type, confidence, self.extract(text))
