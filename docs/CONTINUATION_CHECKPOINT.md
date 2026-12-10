# Continuation checkpoint — 2026-12-10

> **Read this file first when resuming work.** This is the authoritative hand-off for the current development session. It supplements `PROJECT_STATE.md`; where older sections in that file conflict with this checkpoint, use the newer status below.

## Repository position

- Repository: https://github.com/moeinmehrabanstarboy/instagram-automation
- Active integration branch: `development`
- `development` base at checkpoint: `ae003840e30e4d9c9ae4913be91bfa821c424bb5`
- Do not develop directly on `main`. Create a short-lived branch from `development`, open a PR, wait for CI, then merge only after review.
- Production/scheduled execution remains on `main`; changes on `development` are not automatically production changes.

## Exact point reached

### Completed and already merged

- The core Instagram content automation, bilingual content generation, carousel rendering, safety/quality checks, publishing queue, duplicate/idempotency protections, retries and interrupted-run recovery are implemented in the repository.
- Database migration runner, migration history/checksum validation, read-only migration check, guarded apply workflow and PostgreSQL integration coverage are implemented.
- CI, dependency audit, Cloudflare Worker code/tests, backup workflows and repository secret scanning are present.
- Earlier CI checkpoint: Python suite 185 passed; Cloudflare Worker suite 18 passed; lint/compile and dependency audit passed.
- Content pipeline has completed Dry Run checks. **No real Instagram post has been published.**

### Currently in progress — PR #18

- PR: https://github.com/moeinmehrabanstarboy/instagram-automation/pull/18
- Branch: `perf/index-foreign-keys-20261210`
- Current PR head: `2e3b5c4726c0fff190e8b650bc0af382fa8ed6c0`
- Goal: add eight indexes covering foreign-key columns reported by the Supabase linter, plus a regression test.
- The SQL migration is additive and has **not** been applied to the live Supabase database.
- Latest CI run for this exact head: `48439561727` — **failed**. Lint and Python compile passed; the test job had 185 passing tests and one failure in `tests/test_database_integration.py::test_postgres_schema_checkpoints_and_content_persistence`.
- Failure detail: the test expected the changed-file checksum error, but the test database first reported that migration `002_index_foreign_keys.sql` was missing from the temporary checkout. Fix the integration-test fixture so it contains the complete ordered migration set before testing checksum drift. Then rerun CI on PR #18.
- Latest dependency security audit for this exact head: `48439561622` — **passed**.
- Do not merge PR #18 until CI passes.

## External services — do not assume ready

### Supabase / encrypted backup

- Project ref: `aioykzoqeygiuyfdvjym`; URL: `https://aioykzoqeygiuyfdvjym.supabase.co`; region: `eu-west-1`; project was observed ACTIVE_HEALTHY.
- Existing live migration ledger previously showed `20261207155610` and `20261207160335`. The new foreign-key index migration from PR #18 is not confirmed applied.
- Backup workflow run `48434423882`, attempt 3, failed at configuration validation because `BACKUP_ENCRYPTION_PASSPHRASE` was shorter than the required 32 characters. Dump/encrypt/upload was skipped; **there is no verified backup from this run**.
- The owner said the four GitHub Secrets were created: `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `BACKUP_ENCRYPTION_PASSPHRASE`. Secret values cannot be read and must never be requested or pasted into chat.
- The passphrase update has not been confirmed. Ask only whether it was updated to a securely generated random value of at least 32 characters; never ask for the value. Do not rerun backup until the owner confirms.
- Private backup bucket access/permissions and successful restore verification are still unconfirmed.

### Cloudflare / Meta / AI

- Cloudflare account/credentials and live Worker deployment are not verified.
- Meta/Instagram account connection and publishing credentials are not verified.
- Gemini is optional; local fallback content generation exists.
- Never claim a live integration is ready without a successful provider-side check.

## What to do next — in this order

1. Resume PR #18. Fix the PostgreSQL integration test fixture described above; rerun CI and the dependency audit; inspect results; merge only if all required checks pass.
2. Ask the owner to confirm the backup passphrase Secret was corrected (without revealing it). Then rerun the encrypted backup workflow and verify upload, private bucket access and restore/archive validation.
3. Inspect the live Supabase schema and migration ledger. Keep migration execution in check-only mode until a verified backup exists and the live schema is reconciled.
4. Complete read-only provider preflight and Cloudflare deployment configuration, without enabling paid services.
5. Verify an eligible Instagram Professional account and official Meta API connection with appropriate adult supervision.
6. Run a non-publishing preflight/Dry Run, review the first content item, and only then consider one explicitly approved test post.

## Non-negotiable safety defaults

- Keep `PUBLISH_ENABLED=false` and `DRY_RUN=true` unless a controlled test is explicitly authorized.
- Do not publish automatically or publish allegations/identifying details.
- Never expose service-role keys, access tokens, API keys, database URLs, backup passphrases or private case material in code, logs, issues, PRs or chat.
- Do not apply production migrations without a verified encrypted backup and explicit authorization.
- Do not enable paid plans, trials or services without explicit approval.
- Account setup and any platform age/identity requirements must be handled by an eligible account owner with appropriate adult supervision.

## Resume instruction

**Start with PR #18 and its failing integration test.** Do not restart completed architecture work, do not treat old CI results as current, and do not assume backup, Cloudflare, Meta or production migration readiness.
