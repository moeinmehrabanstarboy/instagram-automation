# PROJECT_STATE — ردپای حقیقت

Last updated: 2026-12-07

## Mission
Build a no-VPS, zero-cost-first automation system for bilingual educational Instagram content about digital safety and online fraud prevention. Keep private case materials private, never invent facts, and do not automatically publish allegations or identifying details.

## Repository and execution target
- Repository: https://github.com/moeinmehrabanstarboy/instagram-automation
- Visibility: Public
- Active branch and default execution target: `main`
- Work on this repository is separate from Lenya.
- Recovered source ZIP was uploaded and successfully imported. The one-time import workflow was deleted after success.
- Imported source commit: `3bd6341f6def5dd7d37b1aa212fdd72a8261416b`
- No other branch was deleted or altered by this work.

## Product/architecture implemented in source
- Python application for RSS/Atom discovery, safe evergreen fallback, bilingual content generation, privacy/quality checks, visual rendering and official Instagram publishing.
- Gemini is optional; offline educational templates provide fallback content.
- PostgreSQL stores sources, content, publishing queue, analytics, usage events, audit data and durable checkpoints.
- Supabase Storage separates public final media from private encrypted backups.
- Cloudflare Workers provide scheduled dispatch and a protected operations dashboard.
- GitHub Actions run CI, content pipeline, recovery, read-only preflight, Cloudflare deployment, encrypted backup, backup verification and dependency security audit.
- Publishing remains disabled by default; no real Instagram post has been sent.

## Repository changes completed
- Recovered ZIP checked against SHA-256 `4dc1b99b813d2af94c60fb11961a9810b3a490a6b914754648e2e902b9f93288`.
- 77 application files extracted and imported successfully through GitHub Actions.
- One-time importer was removed after import.
- Added CI with PostgreSQL 16 service, Ruff, Python compile, pytest coverage, Worker tests and public repository scan.
- Added scheduled dependency security audit and Dependabot configuration.
- Added scheduled content, recovery, deployment, preflight, encrypted backup and backup verification workflows.
- Updated dispatch/deploy instructions from the previous `development` plan to `main`.
- Fixed the Cloudflare dispatcher to request `main` and updated its test.
- Upgraded Pillow from `12.3.0` to `13.0.0` following GitHub audit findings.
- Fixed Ruff lint findings in source/test files.
- Fixed backup shell handling so generated PostgreSQL environment variables are written to a restricted temporary file before sourcing.
- Supabase provisioned; schema/storage setup completed. `public.rls_auto_enable()` execution revoked from `PUBLIC`, `anon`, and `authenticated`.
- Backup and verification workflows were retried on 2026-12-07 but failed because required GitHub Actions secret values were unavailable to jobs. Logs showed `DATABASE_URL`, `SUPABASE_URL`, and `BACKUP_ENCRYPTION_PASSPHRASE` empty. Do not claim backup success.
- Corrected the stale provider-readiness wording: Supabase exists; Cloudflare, AI provider and Instagram connection do not.

## Test status
- Latest CI run `47864318957` on commit `273d6ab679069f4ba164cadb7a7e431c5a6a389a`: PASS.
- Latest dependency security audit `47864318854` on the same commit: PASS.
- Earlier verified CI `47686547505`: 160 Python tests passed, PostgreSQL 16 integration tests passed, coverage 72%, Ruff/compile/workflow syntax checks passed, 16 Worker tests passed, repository scanner passed.
- Earlier security audit `47686547614`: PASS.
- The latest CI/audit pass confirms the documentation-only commit; it does not establish live provider readiness or successful backups.

## Supabase review
- Project: `aioykzoqeygiuyfdvjym`, region `eu-west-1`.
- Migrations `20261207155610` and `20261207160335` applied.
- Buckets: `truth-trail-media` public; `truth-trail-private-backups` private.
- Live catalog check: all 17 public application tables have RLS enabled and zero policies. This intentionally blocks direct anon/authenticated table access under the current backend-only design; verify that this remains the intended model before exposing any browser/dashboard database access. Backend service-role access must remain server-side.
- No production backup has yet been verified/restored.

## External provider readiness
- Supabase: provisioned as above.
- Cloudflare: `account_only`; no project/token/Worker deployment established.
- AI provider: `not_created`.
- Instagram account: `not_created`.
- Cost policy: `zero`.

## Security and operational guardrails
- `PUBLISH_ENABLED=false` and `DRY_RUN=true` remain the defaults.
- Do not use browser login automation, collect Instagram passwords, bypass platform limits or publish before the owner explicitly approves a controlled test.
- Meta account setup and age/identity requirements must be handled by an eligible account owner, with appropriate adult supervision.
- Keep service-role keys, API keys, access tokens, backup passphrases and private case/victim data out of source, logs, artifacts and public storage.
- Public media bucket is only for sanitized final media; encrypted database snapshots use a separate private bucket.
- No paid service, subscription or trial may be enabled without explicit approval.
- Never send private victim evidence or identifying case data to an AI provider whose data handling is not approved.

## Remaining work
1. Complete source-level security review, especially SQL migration, concurrency, retry/idempotency and backup/restore paths.
2. Configure GitHub Actions secrets (`DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `BACKUP_ENCRYPTION_PASSPHRASE`) in the correct repository scope and rerun backup/verification; investigate why values were absent in jobs. Never share secret values in chat.
3. Configure a least-privilege GitHub App and deploy both Cloudflare Workers.
4. Decide whether an optional AI provider is needed after reviewing current free quota and data-retention terms.
5. Connect an eligible Instagram Professional account using official Meta APIs and required permissions.
6. Run live read-only preflight and Dry Run, then one controlled test post with explicit owner approval; verify returned media ID, permalink, and Insights.

Do not claim production readiness, autonomous posting, backup success or live integrations until their respective real-service checks succeed.
