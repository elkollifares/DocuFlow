# Business process

```mermaid
flowchart TD
    S([Document received]) --> V{Valid PDF?}
    V -->|No| X[Reject and log reason]
    V -->|Yes| D{Duplicate SHA-256?}
    D -->|Yes| U[Link to original and stop]
    D -->|No| O[Digitize with OCR]
    O --> C[Classify invoice, receipt, form, or unknown]
    C --> E[Extract invoice number, date, customer, amount, tax, currency]
    E --> R{Class confidence and required fields pass policy?}
    R -->|No| H[Human review]
    H --> A[Apply validated corrections]
    R -->|Yes| P[Accept automatically]
    A --> Z[Persist SQLite and export JSON/CSV]
    P --> Z
    Z --> Q([Complete])
```

Default thresholds are 65% for classification and 80% for every extracted required field.
Production raises extraction to 90%. A missing field always requires review, regardless of
the aggregate score. The reviewer identity is stored in the document metadata.

## Operational outcomes

| Status | Meaning | Operator action |
|---|---|---|
| `completed` | All thresholds passed | None |
| `needs_review` | Low confidence or missing data | Review in Action Center or the fallback validation API |
| `validated` | Human corrections accepted | None |
| `duplicate` | Same PDF hash already processed | Inspect original if unexpected |
| `invalid` | Not readable/processable as PDF | Correct the source document |
| `failed` | Infrastructure/provider failure | Retry after addressing the logged cause |
