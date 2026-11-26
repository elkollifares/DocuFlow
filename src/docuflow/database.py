from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from docuflow.models import ProcessedDocument, ProcessingStatus


class DocumentRepository:
    """Small SQLite repository with explicit transactions and portable JSON storage."""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    status TEXT NOT NULL,
                    document_type TEXT NOT NULL,
                    processing_mode TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_documents_sha256 ON documents(sha256)"
            )

    def save(self, document: ProcessedDocument) -> ProcessedDocument:
        document.updated_at = datetime.now(UTC)
        payload = document.model_dump_json()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO documents
                    (id, filename, sha256, status, document_type, processing_mode,
                     payload, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    document_type=excluded.document_type,
                    payload=excluded.payload,
                    updated_at=excluded.updated_at
                """,
                (
                    document.id,
                    document.filename,
                    document.sha256,
                    document.status.value,
                    document.document_type.value,
                    document.processing_mode,
                    payload,
                    document.created_at.isoformat(),
                    document.updated_at.isoformat(),
                ),
            )
        return document

    def get(self, document_id: str) -> ProcessedDocument | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return ProcessedDocument.model_validate_json(row["payload"]) if row else None

    def find_completed_by_hash(self, sha256: str) -> ProcessedDocument | None:
        terminal = (
            ProcessingStatus.COMPLETED.value,
            ProcessingStatus.VALIDATED.value,
            ProcessingStatus.NEEDS_REVIEW.value,
        )
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT payload FROM documents
                WHERE sha256 = ? AND status IN (?, ?, ?)
                ORDER BY created_at ASC LIMIT 1
                """,
                (sha256, *terminal),
            ).fetchone()
        return ProcessedDocument.model_validate_json(row["payload"]) if row else None

    def list(self, limit: int = 100) -> list[ProcessedDocument]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM documents ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [ProcessedDocument.model_validate_json(row["payload"]) for row in rows]

    def export_rows(self) -> list[dict]:
        return [json.loads(item.model_dump_json()) for item in self.list(limit=10_000)]
