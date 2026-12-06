# Bootstrap transfer status

This repository is intentionally independent from the Lenya project.

## Current execution target
- Active branch: `main` (as explicitly requested by the repository owner)
- Repository visibility: Public
- Instagram publishing: disabled until external credentials and live preflight are configured

## Import state
The recovered local v1 artifact is a ZIP archive containing 77 project files. The earlier partial base64-segment transfer is retained only as historical bootstrap material and is no longer the active import path.

The importer workflow now expects `bootstrap/source.zip`, verifies it against `bootstrap/SHA256`, checks archive paths, extracts the project, and runs the public-repository validator. The expected SHA-256 is pinned in `bootstrap/SHA256`.

The importer remains dormant until `bootstrap/source.zip` and `bootstrap/IMPORT_READY` are present. Do not create the marker before the exact ZIP has been uploaded and verified.

## Local v1 validation (previously completed)
- Python tests: 158 passed
- Cloudflare Worker tests: 16 passed
- Syntax/compile checks: passed
- Public repository secret scan: passed
- PostgreSQL integration test: skipped because `TEST_DATABASE_URL` was not configured
- Coverage: 65%
- Ruff: not run because installing the tool was blocked by unavailable network/package cache

These are local results, not GitHub Actions results.

## Recovered local artifact and revalidation (2026-12-06)
- The previously generated `instagram-automation-v1.zip` was recovered from the project file library (145,529 bytes; SHA-256 `4dc1b99b813d2af94c60fb11961a9810b3a490a6b914754648e2e902b9f93288`).
- Archive contains 77 project files and was extracted for verification.
- Re-run results: Python tests 158 passed, 1 PostgreSQL integration test skipped because `TEST_DATABASE_URL` is unset; Cloudflare Worker tests 16 passed; Python compile and JavaScript syntax checks passed; public repository scanner passed.
- Important transfer mismatch: the recovered artifact is ZIP, while the dormant importer expects a gzip-compressed tar archive. It must be converted to the expected format (or importer adapted) before import; do not create `IMPORT_READY` until the artifact and checksum are aligned.
- These are local revalidation results, not GitHub Actions or live-service results.

## Remaining work
1. Upload the recovered ZIP as `bootstrap/source.zip` (SHA-256 pinned in `bootstrap/SHA256`).
2. Create `bootstrap/IMPORT_READY` to trigger the importer.
3. Observe the import workflow and verify all imported paths on `main`.
4. Run CI on GitHub and fix any failures.
5. Configure Supabase, Cloudflare and Meta credentials through secrets/settings.
6. Run live preflight and a non-publication check.
7. Perform a permitted test publish and verify returned media ID, permalink and analytics.

Do not claim live Instagram publishing is operational until step 7 succeeds.


## Infrastructure readiness (2026-12-06)
- User-reported provider states: Supabase not_created; Cloudflare account_only; AI provider not_created; Instagram not_created; zero-cost policy.
- Verified repository state: no application source root, Supabase config, or Wrangler config is present on main yet. The initial source transfer remains incomplete (segments 1–17 staged; original segments 18–30 absent).
- Added `docs/INFRASTRUCTURE_SETUP.md` in commit `43d37d7989bcfe9ee601555bb6117e2a134ca3e0`. It documents the zero-cost guardrails, provider setup sequence, secret-handling requirements, and go-live gates.
- No Supabase project, Cloudflare Worker/Cron, AI API key, Meta app, or Instagram publishing connection has been created or deployed by this work.
- Do not create placeholder secrets or configure production integrations until the full source archive is imported and actual configuration contracts can be reviewed.
- Real publishing remains disabled.


## Importer recovery update (2026-12-06)
- Recovered archive is confirmed as a 145,529-byte ZIP with 71 project files and SHA-256 `4dc1b99b813d2af94c60fb11961a9810b3a490a6b914754648e2e902b9f93288`.
- Replaced the dormant importer in commit `d8264a038d4bc150969f30b6ac2e97a9cac22d93` so it accepts the verified ZIP, rejects unsafe paths, requires the expected project root and at least 60 files, then runs the public-repository scanner.
- Added the pinned checksum in commit `fc4b7a885bfa2fb6d4ce7dec3ef71079170afe82`.
- Remaining manual repository action: upload the recovered ZIP as `bootstrap/source.zip`, then create `bootstrap/IMPORT_READY`. The importer is not triggered until both exist.
- No external service credentials or deployments have been created. Real publishing remains disabled.


## Importer verification rerun (2026-12-06)
- Replayed the updated ZIP verification/extraction logic locally against the recovered artifact: SHA-256 matched, 77 files extracted, expected project root present.
- Public repository secret scanner: passed (heuristic scan).
- Python test suite: 158 passed, 1 skipped (PostgreSQL integration requires `TEST_DATABASE_URL`).
- Cloudflare Worker tests: 16 passed.
- These are local artifact checks; the GitHub Actions importer has not run because `bootstrap/source.zip` and `bootstrap/IMPORT_READY` still need to be uploaded/created.
