# PROJECT_STATE — ردپای حقیقت

Last updated: 2026-12-10 (live backup workflow checkpoint)

## Mission
Build a no-VPS, zero-cost-first automation system for bilingual educational Instagram content about digital safety and online fraud prevention. Keep private case materials private, never invent facts, and do not automatically publish allegations or identifying details.

## Repository and execution target
- Repository: https://github.com/moeinmehrabanstarboy/instagram-automation
- Visibility: Public
- Default and scheduled execution branch: `main`.
- Active integration branch: `development`, currently synchronized with `main` at `012abcc921a8d216d4ecb8437ea9dc4b2f3a9eed`; all new development must remain on short-lived branches from `development` and merge back through reviewed PRs.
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

### Latest verified code checkpoint (2026-12-07; source baseline)

### Live operational checkpoint (2026-12-10)
- `main` and `development` currently point to `012abcc921a8d216d4ecb8437ea9dc4b2f3a9eed`; no open pull requests were observed at the checkpoint.
- The owner reports creating all four backup GitHub Secrets: `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` and `BACKUP_ENCRYPTION_PASSPHRASE`. Secret values are intentionally not readable and must never be requested in chat.
- Encrypted PostgreSQL backup workflow run `48434423882`, latest attempt 3, completed with failure at **Validate backup configuration**. The runner emitted the non-secret diagnostic `BACKUP_ENCRYPTION_PASSPHRASE must contain at least 32 characters`; the dump/encrypt/upload step was skipped. Therefore no backup snapshot was created or verified by that run.
- The owner was asked to update `BACKUP_ENCRYPTION_PASSPHRASE` to a newly generated random value of at least 32 characters and store it safely outside GitHub. No confirmation of that change has yet been received as of this checkpoint. Do not rerun the workflow until the owner confirms the update; never ask them to disclose the value.
- `SUPABASE_URL` and `DATABASE_URL` passed their earlier validation gates in the latest attempt before passphrase validation failed; the private Storage bucket metadata check was not reached, so bucket privacy/access remains unverified by the backup workflow.
- Content pipeline and interrupted-run recovery workflows were observed successful in the latest listed runs. These do not prove live Instagram publishing; publishing remains disabled.
- Final `main` and `development` head: `05ca523ae4d4fa7a9e5c4a00ba5c380d1d22abf6`; both branches are identical after PR #15.
- main CI run `47882469719` and dependency audit `47882469961`: **PASS**; Python suite **185 passed, 0 failed, 0 skipped**; coverage **74%**; Cloudflare Worker suite **18 passed, 0 failed**.
- Main dependency audit `47875692898` and development audit `47875667477`: **PASS**; `pip-audit` and public-repository secret scan passed.
- Ruff lint, Python compile, PostgreSQL 16 migration/integration, CLI apply guards, atomic rollback, idempotency, checksum drift, RLS/grant checks, and CRLF/LF portability: **PASS**.
- Both Cloudflare Worker syntax checks and all **18 Worker tests**: **PASS**.
- Workflow YAML/Bash validation, step-scoped secret policy, Cloudflare runtime-secret deployment tests, legacy Action-version regression, README table regression, RSS PII sanitization, backup size/decrypt/archive verification policy and backup subprocess secret isolation: **PASS**.
- Offline pipeline Dry Run produced bilingual fallback captions, five carousel assets and a valid manifest; no Instagram post was sent.
- PR #5 (core hardening), PR #6 (post-merge status reconciliation), PR #7 (Cloudflare runtime-secret deployment) and PR #9 (Cloudflare admin-dashboard deployment preflight fix), PR #10 (operational checkpoint documentation sync), PR #11 (post-PR #10 checkpoint correction), PR #12 (dispatcher health endpoint), PR #13 (verified operational checkpoint) PR #14 (final checkpoint SHA/CI correction) and PR #15 (operational state synchronization) were merged. Dependabot PRs #1, #2 and #4 were merged as history-only reconciliation commits because their code was already included; PR #3 had previously been closed after Pillow 13 was integrated.
- Daily dispatcher now exposes a read-only `/healthz` endpoint for post-deployment runtime checks; it returns no configuration or secret data, and `/dispatch` remains token-protected. The admin dashboard also has its own `/healthz` endpoint.
- Cloudflare deployment workflow validates provider configuration and transfers Worker secrets through Wrangler stdin. PR #9 fixed the admin-dashboard preflight so Meta remains optional unless all three Meta settings are configured; regression tests cover this behavior. The workflow has not yet been run against the user's Cloudflare account.
- `development` is fast-forward synchronized with `main`; no development-only commits remain. Main CI and dependency audit after PR #12 passed, including Ruff, compile, PostgreSQL 16 integration, Python tests, Worker syntax/tests and public secret scan.

### Historical baseline
- The 2026-12-06 baseline (`b7b2001`) and its earlier CI runs are retained here as historical records only; the authoritative current result is the post-merge `main` checkpoint above.

## External provider readiness (last owner-reported state)
- Supabase project: active/healthy in the connected project inspection; region `eu-west-1` (West EU). Owner reports all four backup Secrets exist in GitHub, but their values are not visible. The live backup workflow has not yet verified the private bucket because validation stops at passphrase length.
- Direct ChatGPT-to-Supabase authentication: currently blocked by `Access from your region is restricted`; development uses GitHub Actions and versioned SQL migrations instead.
- Cloudflare: `account_only`; no Worker deployment or Cloudflare API credentials have been verified.
- AI provider: `not_created`
- Instagram account: `not_created`
- Cost policy: `zero`
The Supabase project is active/healthy. The owner reports that the four backup Secrets have been created, but no Secret values are visible to the assistant. The latest backup workflow run failed because `BACKUP_ENCRYPTION_PASSPHRASE` did not meet the 32-character minimum; the dump/upload step did not run. Private bucket access, successful backup creation and restore verification remain unconfirmed. Cloudflare Worker deployment and Instagram publishing connection remain unverified.

## Security and operational guardrails
- `PUBLISH_ENABLED=false` and `DRY_RUN=true` remain the defaults.
- Do not use browser login automation, collect Instagram passwords, bypass platform limits or publish before the owner explicitly approves a controlled test.
- Meta account setup and any age/identity requirements must be handled by an eligible account owner, with appropriate adult supervision.
- Keep service-role keys, API keys, access tokens, backup passphrases and private case/victim data out of source, logs, artifacts and public storage.
- Public media bucket is only for sanitized final media; encrypted database snapshots use a separate private bucket.
- No paid service, subscription or trial may be enabled without explicit approval.
- Never send private victim evidence or identifying case data to an AI provider whose data handling is not approved.

## Remaining work
1. Owner must update `BACKUP_ENCRYPTION_PASSPHRASE` to a securely generated random value of at least 32 characters and confirm completion without sharing it; then rerun and inspect the backup workflow. No Secret values should be shared in chat or committed to the repository.
2. Confirm both Supabase Storage buckets and perform a live read-only connectivity/preflight check; backup workflow must verify the private bucket before any backup can be considered successful.
3. Verify a current encrypted backup and review the live database schema before any migration apply; the migration workflow is available on `main` but must remain check-only until those safeguards are confirmed.
4. Run **Apply versioned PostgreSQL migrations** from `main` in check-only mode first; only after checking its output and the backup may the authorized owner set both confirmation inputs to true.
5. Review migration adoption for any pre-existing schema before applying to the live Supabase database; CI covers a fresh PostgreSQL 16 database, while the real project has not yet been connected.
6. Configure the GitHub App and Cloudflare credentials; the updated Deploy Cloudflare Workers workflow now provisions each Worker’s runtime secrets automatically after deployment.
7. Decide whether an optional AI provider is needed after reviewing current free quota and data-retention terms.
8. Connect an eligible Instagram Professional account using official Meta APIs and required permissions.
9. Run live read-only preflight and Dry Run, then one controlled test post with explicit owner approval; verify returned media ID, permalink, and Insights.

Do not claim production readiness, autonomous posting, backup success or live integrations until their respective real-service checks succeed.
