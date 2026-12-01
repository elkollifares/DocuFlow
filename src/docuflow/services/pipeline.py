from __future__ import annotations

import hashlib
import logging
import tempfile
from pathlib import Path

from docuflow.config import Settings
from docuflow.database import DocumentRepository
from docuflow.integrations.uipath import UiPathClient, extraction_fields
from docuflow.models import DocumentType, FieldResult, ProcessedDocument, ProcessingStatus
from docuflow.services.exporter import ResultExporter
from docuflow.services.field_mapper import map_fields
from docuflow.services.local_processor import LocalDocumentProcessor
from docuflow.services.ocr import LocalDigitizer

LOGGER = logging.getLogger(__name__)


class DocumentPipeline:
    def __init__(
        self,
        settings: Settings,
        repository: DocumentRepository,
        uipath: UiPathClient | None = None,
    ):
        self.settings = settings
        self.repository = repository
        self.uipath = uipath
        self.digitizer = LocalDigitizer(settings.ocr_languages, settings.tesseract_cmd)
        self.local = LocalDocumentProcessor()
        self.exporter = ResultExporter(settings.output_dir)

    def process(self, filename: str, content: bytes) -> ProcessedDocument:
        sha256 = hashlib.sha256(content).hexdigest()
        document = ProcessedDocument(
            filename=Path(filename).name,
            sha256=sha256,
            processing_mode=self.settings.processing_mode,
        )
        duplicate = self.repository.find_completed_by_hash(sha256)
        if duplicate:
            document.status = ProcessingStatus.DUPLICATE
            document.duplicate_of = duplicate.id
            return self.repository.save(document)

        document.status = ProcessingStatus.PROCESSING
        self.repository.save(document)
        try:
            if self.settings.processing_mode == "local":
                self._process_local(document, content)
            else:
                self._process_uipath(document, content)
            self._apply_review_policy(document)
            self.repository.save(document)
            self.exporter.export_json(document)
            self.exporter.export_csv(document)
            return document
        except ValueError as exc:
            LOGGER.info("Invalid document %s: %s", document.id, exc)
            document.status = ProcessingStatus.INVALID
            document.error = str(exc)
        except Exception as exc:
            LOGGER.exception("Processing failed for %s", document.id)
            document.status = ProcessingStatus.FAILED
            document.error = str(exc)
        return self.repository.save(document)

    def _process_local(self, document: ProcessedDocument, content: bytes) -> None:
        text, metadata = self.digitizer.digitize(content)
        result = self.local.process(text)
        document.document_type = result.document_type
        document.classification_confidence = result.classification_confidence
        document.fields = result.fields
        document.metadata = {**metadata, "fallback": True, "text_length": len(text)}

    def _process_uipath(self, document: ProcessedDocument, content: bytes) -> None:
        if not self.uipath:
            raise RuntimeError("UiPath client is not configured")

        extractor_id = self.settings.uipath_extractor_id

        if not extractor_id:
            raise ValueError("UiPath extractor ID is not configured")

        # 1. Digitization
        with tempfile.NamedTemporaryFile(suffix=".pdf") as stream:
            stream.write(content)
            stream.flush()

            document_id = self.uipath.digitize(
                Path(stream.name),
                api_version=self.settings.uipath_api_version,
            )

        document.provider_document_id = document_id

        self.uipath.poll(
            lambda: self.uipath.digitization_result(
                document_id,
                api_version=self.settings.uipath_api_version,
            )
        )

        # 2. Synchronous extraction (DU V1; limited to five pages by UiPath)
        result = self.uipath.extract_data(
            extractor_id=extractor_id,
            document_id=document_id,
        )

        # 3. Document type (pre-routed)
        document.document_type = DocumentType.INVOICE
        document.classification_confidence = 1.0

        # 4. Normalize extracted fields
        raw_fields = extraction_fields(result)

        mapped_fields = map_fields(
            raw_fields,
            document.document_type.value,
        )

        document.fields = {}

        for name, (value, confidence) in mapped_fields.items():
            document.fields[name] = FieldResult(
                value=value,
                confidence=confidence,
                source="uipath",
            )

        # 5. Metadata
        document.metadata.update(
            {
                "fallback": False,
                "uipath_project_type": self.settings.uipath_project_type,
                "extractor_id": extractor_id,
                "extraction_mode": "synchronous",
                "classification": "pre-routed invoice",
            }
        )

    @staticmethod
    def _document_type(value: str) -> DocumentType:
        lowered = value.lower()
        if "invoice" in lowered:
            return DocumentType.INVOICE
        if "receipt" in lowered:
            return DocumentType.RECEIPT
        if lowered not in {"", "unknown"}:
            return DocumentType.FORM
        return DocumentType.UNKNOWN

    def _apply_review_policy(self, document: ProcessedDocument) -> None:
        review = document.classification_confidence < self.settings.classification_threshold
        required = {"date", "customer_name", "amount", "currency"}
        if document.document_type == DocumentType.INVOICE:
            required.add("invoice_number")
        for name in required:
            if name not in document.fields:
                document.fields[name] = FieldResult(source=document.processing_mode)
        for name, field in document.fields.items():
            field.needs_review = (
                (field.value is None and name in required)
                or (
                    field.value is not None
                    and field.confidence < self.settings.confidence_threshold
                )
            )
            review = review or field.needs_review
        document.status = ProcessingStatus.NEEDS_REVIEW if review else ProcessingStatus.COMPLETED
