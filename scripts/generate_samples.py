from __future__ import annotations

from pathlib import Path

import pymupdf
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "samples" / "input"


def make_pdf(name: str, title: str, lines: list[str]) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / name
    pdf = canvas.Canvas(str(target), pagesize=LETTER)
    pdf.setTitle(title)
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(72, 740, title)
    pdf.setFont("Helvetica", 11)
    y = 700
    for line in lines:
        pdf.drawString(72, y, line)
        y -= 24
    pdf.save()
    print(target.relative_to(ROOT))


def make_scanned_pdf(source_name: str, target_name: str) -> None:
    """Rasterize a generated PDF so it contains no embedded text layer."""
    source = pymupdf.open(OUTPUT / source_name)
    target = pymupdf.open()
    for page in source:
        output_page = target.new_page(width=page.rect.width, height=page.rect.height)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        output_page.insert_image(output_page.rect, stream=pixmap.tobytes("png"))
    output = OUTPUT / target_name
    target.save(output)
    target.close()
    source.close()
    print(output.relative_to(ROOT))


def main() -> None:
    make_pdf(
        "synthetic_invoice.pdf",
        "INVOICE",
        [
            "Invoice Number: INV-2026-1001",
            "Invoice Date: 2026-11-15",
            "Bill To: Northwind Analytics Inc.",
            "Subtotal: $1,200.00",
            "Tax: $156.00",
            "Amount Due: USD $1,356.00",
        ],
    )
    make_pdf(
        "synthetic_receipt.pdf",
        "RECEIPT",
        [
            "Receipt No: RCPT-2002",
            "Date: November 20, 2026",
            "Customer: Jane Example",
            "Subtotal: CAD $42.50",
            "HST: $5.53",
            "Total: CAD $48.03",
            "Thank you for your purchase",
        ],
    )
    make_pdf(
        "synthetic_form.pdf",
        "CUSTOMER ONBOARDING FORM",
        [
            "Name: Alex Example",
            "Date: 2026-11-21",
            "Customer Number: CUST-88",
            "Signature: Alex Example",
        ],
    )
    make_scanned_pdf("synthetic_invoice.pdf", "synthetic_scanned_invoice.pdf")


if __name__ == "__main__":
    main()
