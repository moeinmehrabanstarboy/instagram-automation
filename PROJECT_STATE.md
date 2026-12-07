# PROJECT_STATE — ردپای حقیقت

Last updated: 2026-12-07 (post-merge reconciliation)

## Mission
Build a no-VPS, zero-cost-first automation system for bilingual educational Instagram content about digital safety and online fraud prevention. Keep private case materials private, never invent facts, and do not automatically publish allegations or identifying details.

## Repository and execution target
- Repository: https://github.com/moeinmehrabanstarboy/instagram-automation
- Visibility: Public
- Default and scheduled execution branch: `main`.
- Active integration branch: `development`, fast-forward synchronized to `main` at `ccb0b5e5200b21b9e54ed39b67bdde60e39687e1` after all reviewed changes were merged.
- Work on this repository is separate from Lenya.
- Recovered source ZIP was uploaded and successfully imported. The one-time import workflow was deleted after success.
- Imported source commit: `3bd6341f6def5dd7d37b1aa212fdd72a8261416b`
- No other branch was deleted or altered by this work.

- Reconciled the five-commit `main` divergence into this development history using a two-parent merge commit; preserved all development migration/security work and incorporated the latest atomic run-claim and guarded `begin_run` concurrency fixes from `main`.

## Product/architecture implemented in source
- Python application for RSS/Atom discovery, safe evergreen fallback, bilingual content generation, privacy/quality checks, visual rendering and official Instagram publishing.
- Gemini is optional; offline educational templates provide fallback content.
- PostgreSQL stores sources, content, publishing queue, analytics, usage events, audit data and durable checkpoints.
- Supabase Storage separates public final media from private encrypted backups.
- Cloudflare Workers provide scheduled dispatch and a protected operations dashboard.
- GitHub Actions run CI, content pipeline, recovery, read-only preflight, Cloudflare deployment, encrypted backup, backup verification and dependency security audit.
- Publishing remains disabled by default; no real Instagram post has been sent.

## Repository changes completed on 2026-12-06 and 2026-12-07
- Recovered ZIP checked against SHA-256 `4dc1b99b813d2af94c60fb11961a9810b3a490a6b914754648e2e902b9f93288`.
- 77 application files extracted and imported successfully through GitHub Actions.
- GitHub App permission limitation for writing `.github/workflows` was handled by importing application files first and creating workflows separately.
- One-time importer was removed after import.
- Added CI with PostgreSQL 16 service, Ruff, Python compile, pytest coverage, Worker tests and public repository scan.
- Added scheduled dependency security audit and Dependabot configuration.
- Added scheduled content, recovery, deployment, preflight, encrypted backup and backup verification workflows.
- Updated all repository dispatch/deploy instructions from the previous `development` plan to `main`.
- Fixed the Cloudflare dispatcher to request `main` and updated its test.
- Upgraded Pillow from `12.3.0` to `13.0.0` because GitHub's audit reported vulnerabilities in the former version.
- Latest observed security audit after Pillow fix: PASS (dependency audit and public repository secret scan).
- Fixed Ruff lint findings in the source/test files. The exact-head Pull Request CI and dependency audit completed successfully after the fixes.
- Fixed database backup shell step so the generated PostgreSQL environment variables are written to the restricted temporary file before sourcing. Live backup execution remains unverified until Supabase secrets and private bucket are configured.
- Added `src/instagram_automation/migrations.py`: ordered version discovery, SHA-256 integrity checks, transaction-scoped PostgreSQL advisory lock, transactional execution and append-only migration history.
- Added read-only `truth-trail migrate --check` and changed the default migration target to the ordered `migrations/` directory; `truth-trail migrate` now defaults to status-only. Explicit `--apply` is rejected unless GitHub Actions is running on `main` with the workflow approval environment set. Migration re-runs are no-ops and changed/missing applied files stop safely. SHA-256 checksums normalize CRLF/LF for Windows/Linux parity.
- Added manual GitHub Actions workflow `database-migrate.yml`; default is check-only and the entire job is main-only with an explicit main checkout. Actual application requires `confirm_apply=true` and `backup_verified=true`; it validates `DATABASE_URL` TLS, verifies the latest encrypted private backup immediately before applying migrations, scopes Supabase secrets to the backup-verification step, and uses read-only repository permissions.
- Added migration ordering/filename/line-ending/history tests, PostgreSQL integration assertions for read-only behavior, atomic rollback, idempotency and checksum drift, CLI apply-guard tests, workflow policy tests and `docs/database-migrations.md`.
- Fixed two literal `\\n` sequences that had broken row breaks in the README Secrets/Variables tables and added a regression test.
- Narrowed Supabase, Meta, Gemini and Cloudflare credentials from Workflow/Job-level environments to only the individual preflight, execution, validation and deploy steps which require them; added repository-wide tests to prevent inherited secrets.
- Upgraded `actions/checkout`, `actions/setup-python` and `actions/setup-node` to major version 7 throughout all nine workflows, removing the observed Node.js 20 deprecation warning; added a regression test against the old major versions.
- Strengthened the offline pipeline smoke test to inspect generated Persian/English fallback captions, five rendered carousel assets and the manifest in Dry Run without publishing.
- Extended RSS source sanitization to normalize Persian/Arabic-Indic numerals and redact phone numbers and physical address patterns before metadata is reused; parser and sanitizer tests cover these inputs.
- Hardened `public.schema_migrations`: RLS is enabled and all privileges are revoked from `PUBLIC`, `anon` and `authenticated` (Supabase-specific roles are checked conditionally, preserving plain PostgreSQL CI compatibility); unit and PostgreSQL 16 integration tests verify access controls.
- Hardened encrypted backup rotation: the encrypted snapshot must fit the verifier's 500 MiB limit, is decrypted and checked with `pg_restore --list` before upload/manifest replacement, and the previous snapshot is preserved on validation failure.
- Scoped the Supabase project URL and Service Role key out of `pg_dump` and GPG subprocess environments; only upload `curl` requests read the restricted auth configuration file.

## Test status
### Previously completed local archive checks
- Python tests: 158 passed; 1 PostgreSQL test skipped without `TEST_DATABASE_URL`.
- Cloudflare Worker tests: 16 passed.
- Python compile, JavaScript syntax and heuristic public repository scanner: passed.
- Local network/DNS was unavailable, so installing fresh tooling (including Ruff) locally was not possible.

### Latest verified code checkpoint (2026-12-07)
- Verified development head: `91c379a17e0b474439633b684607702828220a91`.
- Push CI run `47787842547`: **PASS**; Python suite **180 passed, 0 failed, 0 skipped**; coverage **74%**.
- Pull Request CI run `47787849883`: **PASS**; Python suite **180 passed, 0 failed, 0 skipped**; coverage **74%**.
- Dependency security audit: Push `47787842622` and Pull Request `47787849919`: **PASS**; `pip-audit` reported no known vulnerabilities and the public-repository heuristic scan passed.
- Ruff lint, Python compile, PostgreSQL 16 migration/integration, CLI apply guards, atomic rollback, idempotency, checksum drift, RLS/grant checks, and CRLF/LF portability: **PASS**.
- Both Cloudflare Worker syntax checks and all **16 Worker tests**: **PASS**.
- Workflow YAML/Bash validation, step-scoped secret policy, legacy Action-version regression, README table regression, RSS PII sanitization, backup size/decrypt/archive verification policy and backup subprocess secret isolation: **PASS**.
- Offline pipeline Dry Run produced bilingual fallback captions, five carousel assets and a valid manifest; no Instagram post was sent.
- Actions use major version 7; no Node.js 20 deprecation warning was present in the exact-head CI log.
- PR #5 was merged to `main` as `40b13241fe2ad57e5337366ede1d2aa52f6c4b81`; Dependabot PRs #1, #2 and #4 were also merged as history-only reconciliation commits because their code was already included. PR #3 had previously been closed after Pillow 13 was integrated.
- Final `main` head: `ccb0b5e5200b21b9e54ed39b67bdde60e39687e1`. CI run `47872107211` and dependency audit run `47872107210`: PASS; Python suite 181 passed, coverage 74%, PostgreSQL 16 integration and 16 Worker tests passed.
- `development` was fast-forwarded to the same `main` head; comparison now has no outstanding development-only changes.

### Verified `main` baseline (2026-12-06)
- Latest main baseline commit: `b7b2001873b2d17f11ca048d100a6b99d51b30aa`.
- CI run `47686675285`: PASS. Dependency security audit run `47686675184`: PASS.
- Earlier full report on its parent baseline commit `a72ad4e05315d805d4270a73057bd37678399fa0`, run `47686547505`: PASS.
- Python test suite: **160 passed, 0 failed, 0 skipped**.
- PostgreSQL 16 service was connected in the same CI job; database/integration tests ran and passed.
- Coverage: **72%**.
- Ruff lint: PASS.
- Python compile: PASS.
- Bash syntax validation (`bash -n`) across every GitHub Actions workflow run script: PASS.
- Both Cloudflare Workers JavaScript syntax checks: PASS.
- Cloudflare Worker tests: **16 passed, 0 failed, 0 skipped**.
- Public repository scanner: PASS (heuristic scan).
- Dependency security audit run `47686547614`: PASS; dependency audit and public repository scan both succeeded.
- Earlier failed/cancelled runs are historical and superseded by these verified runs.

## External provider readiness (last owner-reported state)
- Supabase project: `created` (owner-reported); region `West EU (Ireland)`; dashboard access confirmed. GitHub connection secrets, Storage buckets and live database connection are not yet independently verified.
- Direct ChatGPT-to-Supabase authentication: currently blocked by `Access from your region is restricted`; development uses GitHub Actions and versioned SQL migrations instead.
- Cloudflare: `account_only`
- AI provider: `not_created`
- Instagram account: `not_created`
- Cost policy: `zero`
The Supabase project exists, but no provider access token, GitHub database Secret, Storage Bucket, Worker deployment or live Instagram publishing connection has been verified here.

## Security and operational guardrails
- `PUBLISH_ENABLED=false` and `DRY_RUN=true` remain the defaults.
- Do not use browser login automation, collect Instagram passwords, bypass platform limits or publish before the owner explicitly approves a controlled test.
- Meta account setup and any age/identity requirements must be handled by an eligible account owner, with appropriate adult supervision.
- Keep service-role keys, API keys, access tokens, backup passphrases and private case/victim data out of source, logs, artifacts and public storage.
- Public media bucket is only for sanitized final media; encrypted database snapshots use a separate private bucket.
- No paid service, subscription or trial may be enabled without explicit approval.
- Never send private victim evidence or identifying case data to an AI provider whose data handling is not approved.

## Remaining work
1. Confirm GitHub Secrets and both Supabase Storage buckets, then perform a live read-only connectivity/preflight check. The migration workflow is now present on `main`; do not apply migrations until the live schema has been reviewed and a verified backup exists.
2. Configure the GitHub `DATABASE_URL` Secret securely, create the private backup and public final-media buckets, and verify a current backup.
3. Run **Apply versioned PostgreSQL migrations** from `main` in check-only mode first; only after checking its output and the backup may the authorized owner set both confirmation inputs to true.
4. Review migration adoption for any pre-existing schema before applying to the live Supabase database; CI covers a fresh PostgreSQL 16 database, while the real project has not yet been connected.
5. Configure a GitHub App with only required repository permissions and deploy both Cloudflare Workers.
6. Decide whether an optional AI provider is needed after reviewing current free quota and data-retention terms.
7. Connect an eligible Instagram Professional account using official Meta APIs and required permissions.
8. Run live read-only preflight and Dry Run, then one controlled test post with explicit owner approval; verify returned media ID, permalink, and Insights.

Do not claim production readiness, autonomous posting, backup success or live integrations until their respective real-service checks succeed.
