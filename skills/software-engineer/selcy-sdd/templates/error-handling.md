# Error Handling and Observability

The contract for failure. When something breaks, every layer fails the same way, so a builder never invents an error shape mid feature.

## Error Response Shape

Every API response — success and failure alike — is this envelope:

```json
{
  "ok": true,
  "data": { "id": "trx_01", "jumlah": 25000 },
  "error": null
}
```

```json
{
  "ok": false,
  "data": null,
  "error": {
    "code": "E_VALIDATION",
    "message": "Jumlah melebihi batas transaksi.",
    "category": "validation",
    "retryable": false
  }
}
```

Four fields, and the invariants are the contract, not the field list:

- **`ok`** — boolean, always present. The one branch a client reads first.
- **`data`** — the payload on success, `null` on failure. `ok: false` with a non-null
  `data` is malformed, not a partial success.
- **`error.code`** — a machine-readable `SCREAMING_SNAKE` token, stable across releases.
  Clients switch on it; it is the only `error` field code may depend on.
- **`error.message`** — one plain sentence a user can read. Never a stack trace, never an
  internal module or function name, never a raw database message.
- **`error.category`** — one row of the table below. Categories drive retry policy and
  status mapping; a category not in the table is a spec gap, not a new category to invent.
- **`error.retryable`** — boolean, always present. A client that retries without checking
  this will retry a validation error until it burns its budget.

`ok: true` implies `error: null`; `ok: false` implies `data: null` and a fully populated
`error` object. Partially populated `error` is a failed error path, not a special case.

This is the seed shape, not a verdict: a project with a non-HTTP boundary (a CLI exit
code, a message-queue payload) adapts the envelope to that boundary and keeps the four
invariants — one discriminator a reader can branch on, one stable machine code, one human
sentence, a retry policy that is stated, not inferred.

One shape for every API response, success and failure. A client can rely on it everywhere.

## Error Categories

| Category | Meaning | HTTP status | Retryable |
| --- | --- | --- | --- |
| `validation` | Input failed a rule the endpoint enforces — shape, type, or the money invariants above | 400 | no |
| `unauthorized` | No credential, or the credential is invalid | 401 | no |
| `forbidden` | Credential is valid, but this account may not take this action | 403 | no |
| `not_found` | The named resource does not exist | 404 | no |
| `conflict` | State transition rejected — the resource changed under the request | 409 | yes, after re-reading the resource |
| `rate_limit` | Too many requests; the ceiling is the one the invariant names | 429 | yes, after backoff |
| `unavailable` | A downstream dependency is down or timed out | 503 | yes |
| `internal` | Nothing above matched — a server-side invariant was violated | 500 | no |

The table is the whole vocabulary: a writer may not invent a ninth category, and a reader
may not interpret a category the table does not define. A failure that fits no row is a
spec gap — route it to `/selcy-grill`, do not extend the table unilaterally.

## Handling Rules

<HANDLING_RULES_BULLETS>

## Logging

<LOGGING_BULLETS>

What is logged, at what level, and what must never appear in a log line.

## Observability

<OBSERVABILITY_BULLETS>

## User Facing Errors

<USER_FACING_BULLETS>

What the user sees. Plain language, no stack traces, no internal names.
