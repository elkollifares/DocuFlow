from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from dotenv import dotenv_values
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings; environment variables override profile YAML values."""

    model_config = SettingsConfigDict(
        env_prefix="DOCUFLOW_",
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    environment: Literal["development", "testing", "production"] = Field(
        default="development", validation_alias="DOCUFLOW_ENV"
    )
    processing_mode: Literal["local", "uipath"] = "local"
    log_level: str = "INFO"
    database_path: Path = Path("data/docuflow.db")
    output_dir: Path = Path("samples/output")
    confidence_threshold: float = Field(default=0.80, ge=0, le=1)
    classification_threshold: float = Field(default=0.65, ge=0, le=1)
    max_file_size_mb: int = Field(default=20, ge=1, le=100)
    ocr_languages: str = "eng"
    tesseract_cmd: str | None = None

    uipath_cloud_url: str = "https://cloud.uipath.com"
    uipath_organization: str | None = None
    uipath_tenant: str | None = None
    uipath_client_id: str | None = None
    uipath_client_secret: SecretStr | None = None
    uipath_scopes: str = (
        "Du.Digitization.Api Du.Classification.Api Du.Extraction.Api Du.Validation.Api"
    )
    uipath_project_id: str = "00000000-0000-0000-0000-000000000000"
    uipath_api_version: str = "1"
    uipath_classifier_id: str = "ml-classification"
    uipath_extractor_id: str | None = None
    uipath_project_tag: str = "Production"
    uipath_project_type: Literal["predefined", "modern", "ixp"] = "predefined"
    uipath_ixp_document_type_id: str | None = None
    uipath_ixp_api_version: str = "2"
    uipath_poll_interval_seconds: float = Field(default=2, gt=0)
    uipath_poll_timeout_seconds: float = Field(default=300, gt=0)

    @field_validator("database_path", "output_dir", mode="after")
    @classmethod
    def resolve_paths(cls, value: Path) -> Path:
        return value if value.is_absolute() else ROOT / value

    @model_validator(mode="after")
    def validate_uipath(self) -> Settings:
        if self.processing_mode == "uipath":
            required = {
                "DOCUFLOW_UIPATH_ORGANIZATION": self.uipath_organization,
                "DOCUFLOW_UIPATH_TENANT": self.uipath_tenant,
                "DOCUFLOW_UIPATH_CLIENT_ID": self.uipath_client_id,
                "DOCUFLOW_UIPATH_CLIENT_SECRET": self.uipath_client_secret,
                "DOCUFLOW_UIPATH_EXTRACTOR_ID": self.uipath_extractor_id,
            }
            missing = [name for name, value in required.items() if not value]
            if missing:
                raise ValueError(f"UiPath mode requires: {', '.join(missing)}")
            if self.uipath_project_type == "ixp" and not self.uipath_ixp_document_type_id:
                raise ValueError("IXP mode requires DOCUFLOW_UIPATH_IXP_DOCUMENT_TYPE_ID")
        return self


def load_profile(environment: str | None = None) -> dict:
    """Load a non-secret profile. Environment variables still take precedence."""
    import os

    env_file = dotenv_values(ROOT / ".env")
    selected = (
        environment
        or os.getenv("DOCUFLOW_ENV")
        or env_file.get("DOCUFLOW_ENV")
        or "development"
    )
    profile = ROOT / "config" / f"{selected}.yaml"
    if not profile.exists():
        raise ValueError(f"Unknown DOCUFLOW_ENV profile: {selected}")
    with profile.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream) or {}


@lru_cache
def get_settings() -> Settings:
    import os

    values = load_profile()
    env_file = dotenv_values(ROOT / ".env")
    for field_name in Settings.model_fields:
        env_name = (
            "DOCUFLOW_ENV"
            if field_name == "environment"
            else f"DOCUFLOW_{field_name.upper()}"
        )
        value = os.getenv(env_name)
        if value is None:
            value = env_file.get(env_name)
        if value is not None:
            values[field_name] = value
    return Settings(**values)
