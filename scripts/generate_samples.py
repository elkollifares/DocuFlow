from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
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


def rasterize_pdf(source_path: Path, target_path: Path) -> None:
    """Convert a PDF into an image-only PDF for OCR testing."""

    with pymupdf.open(source_path) as source:
        with pymupdf.open() as target:

            for page in source:
                output_page = target.new_page(
                    width=page.rect.width,
                    height=page.rect.height,
                )

                pixmap = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False,
                )

                output_page.insert_image(
                    output_page.rect,
                    stream=pixmap.tobytes("png"),
                )

            target.save(target_path)


def make_scanned_pdf(
    source_name: str,
    target_name: str,
) -> None:
    """Generate a scanned version of a PDF."""

    source = OUTPUT / source_name
    target = OUTPUT / target_name

    rasterize_pdf(source, target)

    print(target.relative_to(ROOT))


def generate_training_invoices(count: int = 28) -> None:
    """Generate synthetic invoices for UiPath training."""

    rng = random.Random(42)

    output_dir = OUTPUT / "training_invoices"
    output_dir.mkdir(parents=True, exist_ok=True)

    vendors = [
        "TechNova Solutions",
        "Atlas Consulting",
        "Global Data Systems",
        "BluePeak Technologies",
        "Vertex Services",
        "CloudBridge Solutions",
        "Digital Horizon",
    ]

    customers = [
        "Northwind Analytics Inc.",
        "Maple Financial Group",
        "Summit Industries",
        "Greenfield Corporation",
        "Silverline Logistics",
        "Oceanic Technologies",
        "Westbridge Consulting",
    ]

    for i in range(1, count + 1):

        vendor = rng.choice(vendors)
        customer = rng.choice(customers)

        invoice_number = f"INV-2026-{2000 + i}"

        invoice_date = date(2026, 1, 1) + timedelta(
            days=rng.randint(0, 330)
        )

        due_date = invoice_date + timedelta(days=30)

        subtotal = Decimal(
            rng.randint(10000, 900000)
        ) / 100

        tax = (
            subtotal * Decimal("0.13")
        ).quantize(Decimal("0.01"))

        total = subtotal + tax

        target = output_dir / f"training_invoice_{i:03d}.pdf"

        pdf = canvas.Canvas(
            str(target),
            pagesize=LETTER,
        )

        pdf.setTitle(invoice_number)

        # Generate different invoice layouts.
        layout = i % 3

        x = 50 if layout == 0 else 72 if layout == 1 else 100
        y = 740

        pdf.setFont("Helvetica-Bold", 22)
        pdf.drawString(x, y, "INVOICE")

        y -= 40

        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(x, y, vendor)

        pdf.setFont("Helvetica", 11)

        lines = [
            f"Invoice Number: {invoice_number}",
            f"Invoice Date: {invoice_date}",
            f"Due Date: {due_date}",
            f"Bill To: {customer}",
            f"Subtotal: ${subtotal:,.2f}",
            f"Tax: ${tax:,.2f}",
            f"Total Amount: CAD ${total:,.2f}",
        ]

        # Change field order depending on layout.
        if layout == 1:
            lines[0], lines[3] = lines[3], lines[0]

        if layout == 2:
            lines[0], lines[1] = lines[1], lines[0]

        y -= 35

        for line in lines:
            pdf.drawString(x, y, line)
            y -= 28 if layout == 2 else 24

        pdf.save()

        # Convert every fourth invoice into a scanned PDF.
        if i % 4 == 0:

            temporary_path = target.with_suffix(".tmp.pdf")

            rasterize_pdf(
                target,
                temporary_path,
            )

            temporary_path.replace(target)

        print(target.relative_to(ROOT))

    print(f"\nGenerated {count} training invoices.")


def main() -> None:

    # Original synthetic invoice.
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

    # Original synthetic receipt.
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

    # Original customer onboarding form.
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

    # Original scanned invoice.
    make_scanned_pdf(
        "synthetic_invoice.pdf",
        "synthetic_scanned_invoice.pdf",
    )

    # Generate additional invoices for UiPath.
    generate_training_invoices(28)

    print("\nAll sample documents generated successfully.")


if __name__ == "__main__":
    main()
