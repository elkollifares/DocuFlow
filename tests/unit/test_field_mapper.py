from docuflow.services.field_mapper import map_fields


def test_invoice_field_ids_map_to_canonical_names() -> None:
    fields = {
        "invoice-no": ("INV-42", 0.99),
        "billing-name": ("Acme", 0.98),
        "custom-field": ("preserved", 0.75),
    }

    assert map_fields(fields, "invoice") == {
        "invoice_number": ("INV-42", 0.99),
        "customer_name": ("Acme", 0.98),
        "custom-field": ("preserved", 0.75),
    }
