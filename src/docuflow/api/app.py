import hashlib
import logging
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status

from docuflow import __version__
from docuflow.config import Settings, get_settings
from docuflow.database import DocumentRepository
from docuflow.integrations.uipath import UiPathClient
from docuflow.models import (
    FieldResult,
    HealthResponse,
    ProcessedDocument,
    ProcessingStatus,
    ValidatedDocumentImport,
    ValidationUpdate,
)
from docuflow.services.exporter import ResultExporter
from docuflow.services.pipeline import DocumentPipeline

LOGGER = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    selected = settings or get_settings()
    logging.basicConfig(
        level=getattr(logging, selected.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    repository = DocumentRepository(selected.database_path)
    cloud_client = UiPathClient(selected) if selected.processing_mode == "uipath" else None
    pipeline = DocumentPipeline(selected, repository, cloud_client)

    app = FastAPI(
        title="DocuFlow IDP API",
        version=__version__,
        description=(
            "Document processing API. Responses identify whether the local fallback or "
            "UiPath Automation Cloud processed each document."
        ),
    )
    app.state.settings = selected
    app.state.repository = repository
    app.state.pipeline = pipeline

    def repo(request: Request) -> DocumentRepository:
        return request.app.state.repository

    @app.get("/health", response_model=HealthResponse, tags=["operations"])
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            environment=selected.environment,
            processing_mode=selected.processing_mode,
            cloud_configured=cloud_client is not None,
        )

    @app.post(
        "/v1/documents/process",
        response_model=ProcessedDocument,
        status_code=status.HTTP_201_CREATED,
        tags=["documents"],
    )
    async def process_document(file: Annotated[UploadFile, File()]) -> ProcessedDocument:
        filename = Path(file.filename or "document.pdf").name
        if file.content_type not in {"application/pdf", "application/octet-stream"}:
            raise HTTPException(status_code=415, detail="Only PDF documents are supported")
        maximum = selected.max_file_size_mb * 1024 * 1024
        content = await file.read(maximum + 1)
        if len(content) > maximum:
            raise HTTPException(status_code=413, detail="Document exceeds configured size limit")
        if not content.startswith(b"%PDF-"):
            raise HTTPException(status_code=422, detail="File does not have a valid PDF signature")
        result = pipeline.process(filename, content)
        if result.status == ProcessingStatus.FAILED:
            raise HTTPException(status_code=502, detail={"id": result.id, "error": result.error})
        return result

    @app.get("/v1/documents", response_model=list[ProcessedDocument], tags=["documents"])
    def list_documents(
        repository: Annotated[DocumentRepository, Depends(repo)],
        limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    ) -> list[ProcessedDocument]:
        return repository.list(limit)

    @app.post(
        "/v1/documents/import",
        response_model=ProcessedDocument,
        status_code=status.HTTP_201_CREATED,
        tags=["integrations"],
    )
    def import_validated_document(
        incoming: ValidatedDocumentImport,
        repository: Annotated[DocumentRepository, Depends(repo)],
    ) -> ProcessedDocument:
        hash_basis = "provided_pdf_sha256"
        digest = incoming.sha256
        if not digest:
            hash_basis = "canonical_import_payload"
            digest = hashlib.sha256(incoming.model_dump_json().encode()).hexdigest()
        duplicate = repository.find_completed_by_hash(digest)
        if duplicate:
            return repository.save(
                ProcessedDocument(
                    filename=Path(incoming.filename).name,
                    sha256=digest,
                    status=ProcessingStatus.DUPLICATE,
                    processing_mode="uipath_studio_web",
                    duplicate_of=duplicate.id,
                )
            )
        document = ProcessedDocument(
            filename=Path(incoming.filename).name,
            sha256=digest,
            status=(
                ProcessingStatus.VALIDATED
                if incoming.reviewer
                else ProcessingStatus.COMPLETED
            ),
            document_type=incoming.document_type,
            classification_confidence=incoming.classification_confidence,
            fields=incoming.fields,
            processing_mode="uipath_studio_web",
            provider_document_id=incoming.provider_document_id,
            metadata={
                "fallback": False,
                "hash_basis": hash_basis,
                "validated_by": incoming.reviewer,
            },
        )
        repository.save(document)
        exporter = ResultExporter(selected.output_dir)
        exporter.export_json(document)
        exporter.export_csv(document)
        return document

    @app.get("/v1/documents/{document_id}", response_model=ProcessedDocument, tags=["documents"])
    def get_document(
        document_id: str, repository: Annotated[DocumentRepository, Depends(repo)]
    ) -> ProcessedDocument:
        document = repository.get(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        return document

    @app.put(
        "/v1/documents/{document_id}/validation",
        response_model=ProcessedDocument,
        tags=["validation"],
    )
    def validate_document(
        document_id: str,
        update: ValidationUpdate,
        repository: Annotated[DocumentRepository, Depends(repo)],
    ) -> ProcessedDocument:
        document = repository.get(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        if document.status not in {ProcessingStatus.NEEDS_REVIEW, ProcessingStatus.COMPLETED}:
            raise HTTPException(status_code=409, detail="Document is not available for validation")
        for name, value in update.fields.items():
            if name in document.fields:
                document.fields[name].value = value
                document.fields[name].confidence = 1.0
                document.fields[name].source = "human_validation"
                document.fields[name].needs_review = False
            else:
                document.fields[name] = FieldResult(
                    value=value,
                    confidence=1.0,
                    source="human_validation",
                    needs_review=False,
                )
        required = {"date", "customer_name", "amount", "currency"}
        if document.document_type.value == "invoice":
            required.add("invoice_number")
        if any(
            name not in document.fields or document.fields[name].value is None
            for name in required
        ):
            raise HTTPException(status_code=422, detail="All required fields must have values")
        document.status = ProcessingStatus.VALIDATED
        document.metadata["validated_by"] = update.reviewer
        repository.save(document)
        exporter = ResultExporter(selected.output_dir)
        exporter.export_json(document)
        exporter.export_csv(document)
        return document

    return app


app = create_app()
