# Life Sciences Vault — technical guide

Independent educational prototype; not affiliated with Veeva or validated for regulated use.

## Architecture
Browser dashboard → HTTP JSON API (app.py) → Vault service (vault.py) → SQLite.
Tables: docs (current state), versions (document ID + version), audit (actor/action/detail/time), config (workflow rules).
Write transactions keep version and audit updates together. Role tokens are configured server-side.

## Run
Python 3.10+; no external packages. Set AUTHOR_TOKEN, REVIEWER_TOKEN and ADMIN_TOKEN to distinct secret values, then run python app.py. Open http://127.0.0.1:8000. APP_DB optionally selects the database path.

## API
All document endpoints require Authorization: Bearer TOKEN.
- GET /documents: inventory.
- GET /documents/{id}: versions and audit.
- POST /documents: title, body (author).
- POST /documents/{id}/revise: body (author, draft only).
- POST /documents/{id}/transition: target (configured role).
- POST /workflow: rules, arrays of [source,target,role] (admin).

## Verification
Run python -m unittest -v engine test_vault.
Lifecycle, persistence, audit count, authorization, configuration and HTTP integration are covered. CI runs on pushes and pull requests.

## Limitations
Shared role credentials are not individual identities; no TLS termination, tamper-evident audit storage, electronic signatures, backup validation, or browser automation. Use synthetic documents only. This is not a certified GxP or 21 CFR Part 11 system. Production use requires independent validation, security review and operational controls.
