from __future__ import annotations

import pymupdf

from docuflow.services.ocr import LocalDigitizer


def test_image_only_pdf_uses_tesseract(invoice_pdf: bytes) -> None:
    source = pymupdf.open(stream=invoice_pdf, filetype="pdf")
    scanned = pymupdf.open()
    for page in source:
        output_page = scanned.new_page(width=page.rect.width, height=page.rect.height)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        output_page.insert_image(output_page.rect, stream=pixmap.tobytes("png"))
    content = scanned.tobytes()
    scanned.close()
    source.close()

    text, metadata = LocalDigitizer().digitize(content)
    assert "INVOICE" in text.upper()
    assert metadata["ocr_engine"] == "tesseract"
    assert metadata["ocr_pages"] == [1]
