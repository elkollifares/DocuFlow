from functools import lru_cache
from typing import Any

import yaml

from docuflow.config import ROOT


@lru_cache
def load_field_mapping(document_type: str) -> dict[str, str]:
    """Load the canonical mapping for a document type."""

    path = ROOT / "config" / "mappings" / f"{document_type}.yaml"

    if not path.exists():
        raise ValueError(f"Mapping not found: {document_type}")

    with path.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}

    fields = config.get("fields")
    if not isinstance(fields, dict) or not all(
        isinstance(source, str) and isinstance(target, str)
        for source, target in fields.items()
    ):
        raise ValueError(f"Invalid field mapping: {document_type}")

    return fields


def map_fields(
    fields: dict[str, tuple[Any, float]],
    document_type: str,
) -> dict[str, tuple[Any, float]]:
    """Convert provider fields into canonical business fields."""

    mapping = load_field_mapping(document_type)

    return {
        mapping.get(field_id, field_id): value
        for field_id, value in fields.items()
    }
