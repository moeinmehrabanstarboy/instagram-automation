# Bootstrap transfer status

This repository is intentionally independent from the Lenya project.

## Current execution target
- Active branch: `main` (as explicitly requested by the repository owner)
- Repository visibility: Public
- Instagram publishing: disabled until external credentials and live preflight are configured

## Import state
The tested local v1 source archive is being transferred in base64 segments. Segments 1–17 have been staged and individually checked against their Git blob SHA-1 values. Some large segments are split into ordered subsegments to avoid truncation during transfer:
- source segment 10: six ordered subsegments
- source segment 15: five ordered subsegments
- source segment 17: five ordered subsegments

The importer currently expects 43 staged files (30 source segments plus the additional split files). The remaining original source segments 18–30 have not yet been staged.

The importer workflow is deliberately dormant until `bootstrap/IMPORT_READY` exists. Do not create that marker or dispatch the importer until every segment is present, the combined archive SHA-256 matches `bootstrap/SHA256`, and the repository public-content validation passes.

## Local v1 validation (previously completed)
- Python tests: 158 passed
- Cloudflare Worker tests: 16 passed
- Syntax/compile checks: passed
- Public repository secret scan: passed
- PostgreSQL integration test: skipped because `TEST_DATABASE_URL` was not configured
- Coverage: 65%
- Ruff: not run because installing the tool was blocked by unavailable network/package cache

These are local results, not GitHub Actions results.

## Remaining work
1. Stage and verify source segments 18–30.
2. Add the expected archive SHA-256 and `IMPORT_READY` marker.
3. Observe the import workflow and verify all imported paths on `main`.
4. Run CI on GitHub and fix any failures.
5. Configure Supabase, Cloudflare and Meta credentials through secrets/settings.
6. Run live preflight and a non-publication check.
7. Perform a permitted test publish and verify returned media ID, permalink and analytics.

Do not claim live Instagram publishing is operational until step 7 succeeds.
