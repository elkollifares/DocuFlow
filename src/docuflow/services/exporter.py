from __future__ import annotations

import csv
import json
from pathlib import Path

from docuflow.models import ProcessedDocument


class ResultExporter:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

    def export_json(self, document: ProcessedDocument) -> Path:
        target = self.output_dir / f"{document.id}.json"
        target.write_text(document.model_dump_json(indent=2), encoding="utf-8")
        return target

    def export_csv(self, document: ProcessedDocument) -> Path:
        target = self.output_dir / f"{document.id}.csv"
        row = {
            "id": document.id,
            "filename": document.filename,
            "status": document.status.value,
            "document_type": document.document_type.value,
            "classification_confidence": document.classification_confidence,
            **{name: field.value for name, field in document.fields.items()},
        }
        with target.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=row.keys())
            writer.writeheader()
            writer.writerow(row)
        return target

    def export_manifest(self, paths: list[Path]) -> str:
        return json.dumps([str(path) for path in paths])
