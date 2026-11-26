from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class DocumentType(StrEnum):
    INVOICE = "invoice"
    RECEIPT = "receipt"
    FORM = "form"
    UNKNOWN = "unknown"


class ProcessingStatus(StrEnum):
    RECEIVED = "received"
    PROCESSING = "processing"
    NEEDS_REVIEW = "needs_review"
    VALIDATED = "validated"
    COMPLETED = "completed"
    DUPLICATE = "duplicate"
    INVALID = "invalid"
    FAILED = "failed"


class FieldResult(BaseModel):
    value: str | float | None = None
    confidence: float = Field(default=0, ge=0, le=1)
    source: str = "unknown"
    needs_review: bool = False


class ProcessedDocument(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    filename: str
    sha256: str
    status: ProcessingStatus = ProcessingStatus.RECEIVED
    document_type: DocumentType = DocumentType.UNKNOWN
    classification_confidence: float = Field(default=0, ge=0, le=1)
    fields: dict[str, FieldResult] = Field(default_factory=dict)
    processing_mode: str
    provider_document_id: str | None = None
    provider_operation_id: str | None = None
    duplicate_of: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ValidationUpdate(BaseModel):
    fields: dict[str, str | float | None]
    reviewer: str = Field(min_length=1, max_length=200)


class ValidatedDocumentImport(BaseModel):
    """Canonical output accepted from a native Studio Web workflow."""

    filename: str = Field(min_length=1, max_length=255)
    document_type: DocumentType
    classification_confidence: float = Field(ge=0, le=1)
    fields: dict[str, FieldResult]
    provider_document_id: str | None = None
    sha256: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{64}$")
    reviewer: str | None = Field(default=None, max_length=200)


class HealthResponse(BaseModel):
    status: str
    environment: str
    processing_mode: str
    cloud_configured: bool
