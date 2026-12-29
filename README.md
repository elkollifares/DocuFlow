# DocuFlow — Intelligent Document Processing

[![CI](https://github.com/elkollifares/DocuFlow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/elkollifares/DocuFlow/actions/workflows/ci.yml)

DocuFlow is an enterprise-oriented document automation reference implementation for
invoices, receipts, and PDF forms. Its cloud path integrates with UiPath Automation Cloud
and Document Understanding V1. A clearly labelled local mode provides macOS development,
tests, OCR, validation, and exports independently of UiPath Cloud services.

## API preview

![DocuFlow FastAPI Swagger interface processing a synthetic invoice](docs/docuflow-api.png)

## What is implemented

- FastAPI upload, status, list, and human-validation endpoints.
- PDF digitization using embedded text plus Tesseract OCR for image-only pages.
- Local invoice/receipt/form classification and extraction of invoice number, date,
  customer, amount, tax, and currency.
- OAuth 2.0 client-credentials integration for the UiPath DU Framework API.
- Document Understanding V1 digitization with completion polling and synchronous extraction
  through a configurable, pre-routed extractor ID.
- FieldId-based normalization for UiPath camelCase and PascalCase response serializations.
- YAML field maps that translate stable provider field IDs into canonical business fields.
- Confidence gates, missing-field review, SHA-256 duplicates, invalid-document handling,
  terminal failure records, SQLite persistence, JSON, and CSV.
- Cross-platform Studio Web workflow build specification with Action Center validation.
- Synthetic PDFs, unit/integration/functional tests, Ubuntu GitHub Actions CI, and separate
  development/testing/production profiles.

## Execution modes

| Mode | Purpose | OCR/extraction | Human review |
|---|---|---|---|
| `local` | Development, CI, offline demonstrations | PDF text/Tesseract + deterministic rules | REST validation endpoint |
| `uipath` | Automation Cloud integration | DU V1 digitization + pre-routed synchronous extraction | Confidence-based review status |

Every record includes `processing_mode`; local records also include
`metadata.fallback=true`. Cloud execution requires UiPath Automation Cloud credentials and
tenant configuration.

## Quick start on macOS

Prerequisites: Python 3.11+ and Homebrew Tesseract.

```bash
brew install tesseract
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/generate_samples.py
uvicorn docuflow.api.app:app --reload
```

Open <http://127.0.0.1:8000/docs>, or process a sample:

```bash
curl -F 'file=@samples/input/synthetic_invoice.pdf;type=application/pdf' \
  http://127.0.0.1:8000/v1/documents/process
```

Results appear in `samples/output/` and the development SQLite database is created under
`data/`. Both are gitignored.

## Configuration

Copy `.env.example` to `.env`. `DOCUFLOW_ENV` selects `config/development.yaml`,
`config/testing.yaml`, or `config/production.yaml`; environment variables and `.env` values
override profile values. Never commit credentials.

To use Automation Cloud, set `DOCUFLOW_PROCESSING_MODE=uipath` and fill the organization,
tenant, client ID, client secret, project ID, and `DOCUFLOW_UIPATH_EXTRACTOR_ID`. The client
uses the OAuth 2.0 client-credentials flow, waits for digitization to succeed, then calls the
configured V1 extractor synchronously. UiPath limits synchronous extraction to five pages;
this path has not been live-tested by the automated test suite. Retrieve project and
extractor IDs from the tenant's DU Framework Discovery API/Swagger rather than guessing
them.

UiPath fields are normalized by stable `fieldId`/`FieldId` values rather than display names.
The mapping for invoices lives in `config/mappings/invoice.yaml`. Add a YAML file with a
`fields` mapping for each supported document type; unmapped field IDs are preserved as-is.
The current cloud pipeline is deliberately pre-routed to invoices, while local mode retains
its invoice, receipt, and form processing behavior.

## Manual regression testing with Zephyr Scale

[docuflow_zephyr.py](docuflow_zephyr.py) prepares seven manual test cases for Zephyr Scale Cloud. Use synthetic PDFs, local processing and an isolated database so every run starts with known data.

```mermaid
flowchart TD
    A[Synthetic PDF] --> B{Valid and new?}
    B -->|No| C[Check rejection or duplicate status]
    B -->|Yes| D{Required fields complete?}
    D -->|No| E[Review and correct the record]
    D -->|Yes| F[Compare JSON and CSV with the PDF]
    E --> F
```

| Test case | Acceptance criterion |
| --- | --- |
| Invoice | Amount, tax and currency match the source invoice. |
| Duplicate | Submitting the same bytes twice produces no second payable invoice. |
| Missing field | An invoice without an amount requires human review. |
| Invalid PDF | Malformed input is rejected without a successful export. |
| Review | A corrected amount persists when the record is retrieved again. |
| OCR | The image-only invoice yields matching fields or flags uncertain values for review. |
| Export | JSON and CSV agree on the invoice number and amount. |

### Run a test cycle

1. Preview the cases from the repository root with `python3 docuflow_zephyr.py`.
2. Set `ZEPHYR_PROJECT` to the Jira project key and supply `ZEPHYR_TOKEN` through your local environment. Run `python3 docuflow_zephyr.py --publish` once to create the cases on the global Zephyr Scale Cloud endpoint. Check for existing cases before retrying.
3. In Zephyr, add the seven cases to a cycle named for the build. Record the document ID, expected value, observed value and status for each execution. Link failures to Jira issues and repeat the affected cases after a fix.

GitHub Actions runs the automated suite on Ubuntu with Python 3.11 and 3.12, Tesseract, Ruff and an 80% minimum coverage threshold. The Zephyr cycle records manual acceptance results separately.

## Tests and quality

```bash
ruff check src tests scripts
pytest --cov=docuflow --cov-report=term-missing
```

The live cloud discovery test is opt-in and is skipped by default:

```bash
DOCUFLOW_RUN_UIPATH_CLOUD_TESTS=1 pytest -m cloud
```

This sends a real authenticated discovery request and therefore requires a configured
`.env`. It does not validate live digitization or extraction. Local tests use generated PDFs
or HTTP mock transports and incur no UiPath consumption.

## Repository guide

- [`src/docuflow/`](src/docuflow/) — API, pipeline, SQLite, local OCR, and UiPath client.
- [`workflows/`](workflows/) — audited Studio Web build specification.
- [`docs/architecture.md`](docs/architecture.md) — components, data flow, and trust boundaries.
- [`docs/business-process.md`](docs/business-process.md) — process and operational statuses.
- [`docs/uipath-studio-web.md`](docs/uipath-studio-web.md) — exact manual cloud setup,
  execution, and deployment steps with official UiPath references.
- [`docs/api.md`](docs/api.md) — backend endpoints and validation contract.
- [`docs/deployment.md`](docs/deployment.md) — environment promotion and operations.
- [`tests/`](tests/) — unit, integration, functional, and opt-in cloud tests.

The committed PDFs directly under [`samples/input/`](samples/input/) are generated synthetic
fixtures. The generated training corpus under `samples/input/training_invoices/` is ignored.
Keep real customer documents only in ignored local paths such as `samples/private/` or
`uploads/`.

## Testing and Deployment

- Unit, integration and functional tests.
- UiPath API integration tests using mocked HTTP transports.
- Local execution with OCR and document processing.
- Cloud deployment configuration for UiPath Automation Cloud.
- Studio Web and Action Center workflow specifications.

## Official UiPath documentation

- [Getting started with External APIs](https://docs.uipath.com/automation-cloud/automation-cloud/latest/api-guide/getting-started-with-external-apis)
- [Document Understanding API overview](https://docs.uipath.com/document-understanding/automation-cloud/latest/api-guide/api-overview)
- [DU digitization service](https://docs.uipath.com/document-understanding/automation-cloud/latest/api-guide/use-the-digitization-service)
- [IXP models through the DU API](https://docs.uipath.com/ixp/automation-cloud/latest/flow-user-guide/consuming-models-via-du-api)
- [Studio Web Document Understanding activities](https://docs.uipath.com/activities/other/latest/document-understanding/document-understanding-activities-how-to-guides)
