from __future__ import annotations

import io
from pathlib import Path

import pytest
from reportlab.pdfgen import canvas

from docuflow.config import Settings


@pytest.fixture
def invoice_pdf() -> bytes:
    stream = io.BytesIO()
    pdf = canvas.Canvas(stream)
    lines = [
        "INVOICE",
        "Invoice Number: INV-1001",
        "Invoice Date: 2026-11-15",
        "Bill To: Northwind Analytics Inc.",
        "Tax: $13.00",
        "Amount Due: USD $113.00",
    ]
    y = 750
    for line in lines:
        pdf.drawString(72, y, line)
        y -= 24
    pdf.save()
    return stream.getvalue()


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        environment="testing",
        processing_mode="local",
        database_path=tmp_path / "docuflow.db",
        output_dir=tmp_path / "exports",
        log_level="WARNING",
    )
