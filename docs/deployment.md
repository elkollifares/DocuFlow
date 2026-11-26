# Deployment and environments

## Backend

The backend is stateless except for SQLite and exported files. For one instance, mount
`data/` on durable storage. For multiple replicas, replace `DocumentRepository` with a
transactional shared database before production use; SQLite is intentionally the requested
portable export target, not a clustered database.

Run behind TLS with a process supervisor:

```bash
DOCUFLOW_ENV=production uvicorn docuflow.api.app:app --host 0.0.0.0 --port 8000
```

Inject `.env.example` values from the platform secret manager. Never bake `.env` into an
image or commit it. Restrict ingress, cap request body size at the proxy, back up SQLite and
exports, and ship stdout logs to the central logging platform.

## Promotion

| Environment | Profile | Suggested model tag | Credentials |
|---|---|---|---|
| Development | `config/development.yaml` | `Staging` | Dev external app |
| Testing | `config/testing.yaml` | Fixed test version | Test external app |
| Production | `config/production.yaml` | `Production` | Prod external app |

Profile YAML contains non-secret defaults. Environment variables override every profile
value. The production profile intentionally defaults to `uipath`, so it fails fast unless
the cloud credentials are configured.

## Database lifecycle

Schema creation is automatic and idempotent. Back up the database with SQLite's online
backup mechanism or during a quiesced period. Define retention for exported documents and
UiPath validation artifacts according to the organization's privacy policy.
