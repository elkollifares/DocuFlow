# Security policy

## Credentials and tenant information

Never commit `.env`, OAuth client secrets, access tokens, private keys, tenant URLs, or
screenshots containing real organization and tenant identifiers. Keep runtime credentials in
the deployment secret manager. `.env.example` contains names and safe empty placeholders only.

Before committing, run:

```bash
python scripts/check_repository_safety.py
```

The check fails when a local environment file, private key, populated UiPath secret, or
obvious bearer token is tracked. GitHub Actions runs the same check.

## Screenshots and documents

The PDFs under `samples/input/` are generated synthetic fixtures. Do not add customer files
to this directory. Put temporary private inputs under `samples/private/` or `uploads/`; both
paths are ignored by Git.

Before publishing real UiPath screenshots, redact:

- Client ID, client secret, OAuth tokens, and credential assets.
- Automation Cloud organization and tenant names/IDs.
- Folder, bucket, job, action, and document identifiers when they are sensitive.
- Names, email addresses, postal addresses, account numbers, tax numbers, and invoice data
  belonging to real people or customers.

## Reporting a vulnerability

Do not open a public issue containing credentials or customer documents. Contact the
repository owner privately and rotate any credential that may have been exposed.
