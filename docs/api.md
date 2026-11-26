# API contract

Start the service with `uvicorn docuflow.api.app:app --reload` and open `/docs` for the
generated OpenAPI UI.

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Mode and readiness metadata |
| `POST` | `/v1/documents/process` | Upload one PDF as multipart field `file` |
| `POST` | `/v1/documents/import` | Import canonical validated output from Studio Web |
| `GET` | `/v1/documents` | Recent documents |
| `GET` | `/v1/documents/{id}` | Processing result/audit record |
| `PUT` | `/v1/documents/{id}/validation` | Submit fallback human corrections |

The processing response includes `processing_mode` and `metadata.fallback`; consumers must
not treat local fallback results as UiPath results. `fields` are objects with `value`,
`confidence`, `source`, and `needs_review`.

The Studio Web import accepts an optional PDF SHA-256. If omitted, DocuFlow hashes the
canonical import payload for idempotency and records `metadata.hash_basis`; this is not
represented as a source-PDF hash.

Example validation body:

```json
{
  "reviewer": "reviewer@example.com",
  "fields": {
    "invoice_number": "INV-1001",
    "date": "2026-11-15",
    "customer_name": "Northwind Analytics Inc.",
    "amount": 1356.00,
    "tax": 156.00,
    "currency": "USD"
  }
}
```
