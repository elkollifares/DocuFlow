# DocuFlow — Intelligent Document Processing

DocuFlow is an enterprise-oriented document automation reference implementation for
invoices, receipts, and PDF forms. Its primary production path uses UiPath Automation
Cloud, Document Understanding, IXP, Studio Web, and Action Center. A clearly labelled local
fallback provides macOS development, tests, OCR, validation, and exports without pretending
to be a UiPath model.

## API preview

![DocuFlow FastAPI Swagger interface processing a synthetic invoice](docs/docuflow-api.png)

## What is implemented

- FastAPI upload, status, list, and human-validation endpoints.
- PDF digitization using embedded text plus Tesseract OCR for image-only pages.
- Local invoice/receipt/form classification and extraction of invoice number, date,
  customer, amount, tax, and currency.
- Real OAuth 2.0 client-credentials integration for the documented UiPath DU Framework API.
- Document Understanding digitization, classification, asynchronous extraction, polling,
  retries, and normalized results.
- IXP extraction through UiPath's documented DU Framework tag/document-type API.
- Confidence gates, missing-field review, SHA-256 duplicates, invalid-document handling,
  terminal failure records, SQLite persistence, JSON, and CSV.
- Cross-platform Studio Web workflow build specification with Action Center validation.
- Synthetic PDFs, unit/integration/functional tests, macOS GitHub Actions CI, and separate
  development/testing/production profiles.

## Execution modes

| Mode | Purpose | OCR/extraction | Human review |
|---|---|---|---|
| `local` | Development, CI, offline demonstrations | PDF text/Tesseract + deterministic rules | REST validation endpoint |
| `uipath` | Production Automation Cloud integration | DU Framework API and optional IXP project | Native Studio Web + Action Center |

Every record includes `processing_mode`; local records also include
`metadata.fallback=true`. Cloud access is disabled by default and no cloud test has been run
from this repository.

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
tenant, client ID, client secret, project IDs, and model routing values. The client fails
fast if required credentials are missing. Retrieve IDs from the tenant's DU Framework
Discovery API/Swagger rather than guessing them.

`DOCUFLOW_UIPATH_PROJECT_TYPE` controls routing:

- `predefined`: documented `/extractors/{extractorId}/...` routes.
- `modern`: documented `/{tag}/document-types/{documentTypeId}/...` routes.
- `ixp`: the same documented tag/document-type route with API version 2. The configured IXP
  document type is pre-routed; use Studio Web's **Classify Document** before IXP extraction
  when classification is required.

## Tests and quality

```bash
ruff check src tests scripts
pytest --cov=docuflow --cov-report=term-missing
```

The live cloud discovery test is opt-in and is skipped by default:

```bash
DOCUFLOW_RUN_UIPATH_CLOUD_TESTS=1 pytest -m cloud
```

This sends a real authenticated request and therefore requires a configured `.env`. Local
tests use generated PDFs or HTTP mock transports and incur no UiPath consumption.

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
- [`SECURITY.md`](SECURITY.md) — credential, screenshot, and document safety policy.

The committed PDFs under [`samples/input/`](samples/input/) are generated synthetic
fixtures. Keep real customer documents only in ignored local paths such as
`samples/private/` or `uploads/`.

## Cloud verification status

All local functions are exercised by the test suite. The OAuth and DU/IXP URL construction
are tested with mocked HTTP transports. The Studio Web and Action Center steps require a
licensed UiPath Automation Cloud tenant and manual resource/model configuration. They are
documented but **not claimed as executed or validated in a real tenant**.

## Official UiPath documentation

- [Getting started with External APIs](https://docs.uipath.com/automation-cloud/automation-cloud/latest/api-guide/getting-started-with-external-apis)
- [Document Understanding API overview](https://docs.uipath.com/document-understanding/automation-cloud/latest/api-guide/api-overview)
- [DU digitization service](https://docs.uipath.com/document-understanding/automation-cloud/latest/api-guide/use-the-digitization-service)
- [IXP models through the DU API](https://docs.uipath.com/ixp/automation-cloud/latest/flow-user-guide/consuming-models-via-du-api)
- [Studio Web Document Understanding activities](https://docs.uipath.com/activities/other/latest/document-understanding/document-understanding-activities-how-to-guides)
