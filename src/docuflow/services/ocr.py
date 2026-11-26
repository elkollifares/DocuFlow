from __future__ import annotations

import io
import logging

import pymupdf
import pytesseract
from PIL import Image
from pypdf import PdfReader

LOGGER = logging.getLogger(__name__)


class LocalDigitizer:
    """Extract embedded PDF text, using Tesseract OCR for image-only pages."""

    def __init__(self, languages: str = "eng", tesseract_cmd: str | None = None):
        self.languages = languages
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    def digitize(self, content: bytes) -> tuple[str, dict]:
        try:
            reader = PdfReader(io.BytesIO(content))
            page_texts = [(page.extract_text() or "").strip() for page in reader.pages]
        except Exception as exc:
            raise ValueError("The file is not a readable PDF") from exc

        if not page_texts:
            raise ValueError("The PDF contains no pages")

        ocr_pages: list[int] = []
        try:
            pdf = pymupdf.open(stream=content, filetype="pdf")
            for index, text in enumerate(page_texts):
                if len(text) >= 30:
                    continue
                page = pdf.load_page(index)
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                image = Image.open(io.BytesIO(pixmap.tobytes("png")))
                recognized = pytesseract.image_to_string(image, lang=self.languages).strip()
                if recognized:
                    page_texts[index] = recognized
                    ocr_pages.append(index + 1)
        except pytesseract.TesseractNotFoundError:
            LOGGER.warning("Tesseract is unavailable; embedded PDF text only")
        finally:
            if "pdf" in locals():
                pdf.close()

        text = "\n\n".join(page_texts).strip()
        if not text:
            raise ValueError("No text could be digitized from the PDF")
        return text, {
            "page_count": len(page_texts),
            "ocr_engine": "tesseract" if ocr_pages else "embedded_text",
            "ocr_pages": ocr_pages,
        }
