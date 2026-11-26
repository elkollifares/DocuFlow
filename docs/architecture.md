# Architecture

```mermaid
flowchart LR
    A[PDF intake] --> B{Execution path}
    B -->|Native cloud| C[Studio Web cross-platform workflow]
    C --> D[Document Understanding OCR and classification]
    D --> E[DU or IXP extraction]
    E --> F{Confidence policy}
    F -->|Low| G[Action Center review]
    G --> H[Validated Document Data]
    F -->|High| H
    H --> I[FastAPI/export adapter]

    B -->|Local fallback| J[FastAPI]
    J --> K[PDF text or Tesseract OCR]
    K --> L[Deterministic classifier and regex extraction]
    L --> M{Confidence policy}
    M -->|Low| N[REST validation endpoint]
    M -->|High| O[Export]
    N --> O
    I --> O
    O --> P[(SQLite)]
    O --> Q[JSON]
    O --> R[CSV]
```

The cloud and local paths are deliberately separate. `processing_mode=uipath` calls the
UiPath DU Framework API with OAuth 2.0; `processing_mode=local` never calls UiPath and
sets `metadata.fallback=true` on every processed record.

## Trust boundaries

- Credentials exist only in environment variables or the deployment secret store.
- Uploaded files are bounded by `DOCUFLOW_MAX_FILE_SIZE_MB` and checked for PDF type/signature.
- Filenames are reduced to their basename; temporary cloud-upload files are deleted on close.
- SHA-256 duplicate detection occurs before billable processing.
- UiPath access tokens are cached in memory and never logged or persisted.
- SQLite contains normalized results and audit metadata, not source PDF bytes.

## Failure behavior

Transient UiPath HTTP failures (`408`, `429`, and selected `5xx` responses) are retried up
to four total attempts with exponential delay. Asynchronous DU jobs are polled until
`Succeeded`, `Failed`, or timeout. Invalid PDFs become `invalid`; service/model failures
become `failed`; duplicate hashes become `duplicate` without invoking OCR or UiPath.
