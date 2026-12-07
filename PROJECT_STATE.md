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

## Repository changes completed on 2026-12-06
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
- Fixed Ruff lint findings in the source/test files. Fresh full CI result remains the final gate.
- Fixed database backup shell step so generated PostgreSQL environment variables are written to a restricted temporary file before sourcing.
- Supabase project provisioned and schema/storage setup completed. `public.rls_auto_enable()` execution revoked from `PUBLIC`, `anon`, and `authenticated`.
- Backup and verification workflows were retried on 2026-12-07; both still failed because required GitHub Actions secret values were unavailable to the jobs. The backup job log showed `DATABASE_URL`, `SUPABASE_URL`, and `BACKUP_ENCRYPTION_PASSPHRASE` empty. Do not claim backup success.

## Test status
### Previously completed local archive checks
- Python tests: 158 passed; 1 PostgreSQL test skipped without `TEST_DATABASE_URL`.
- Cloudflare Worker tests: 16 passed.
- Python compile, JavaScript syntax and heuristic public repository scanner: passed.
- Local network/DNS was unavailable, so installing fresh tooling (including Ruff) locally was not possible.

### Latest verified GitHub Actions run (2026-12-06)
- Latest verified main commit: `a72ad4e05315d805d4270a73057bd37678399fa0`.
- CI run `47686547505`: PASS.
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
- Supabase: project provisioned (`aioykzoqeygiuyfdvjym`, `eu-west-1`); initial schema migration applied (`20261207155610`), public media bucket and private encrypted-backup bucket created. Follow-up migration `20261207160335` restricts `rls_auto_enable()` execution to trusted roles.
- Cloudflare: `account_only`
- AI provider: `not_created`
- Instagram account: `not_created`
- Cost policy: `zero`
No Cloudflare project, access token, application, Worker deployment or live publishing connection has been created here. Supabase is provisioned as documented above.

## Security and operational guardrails
- `PUBLISH_ENABLED=false` and `DRY_RUN=true` remain the defaults.
- Do not use browser login automation, collect Instagram passwords, bypass platform limits or publish before the owner explicitly approves a controlled test.
- Meta account setup and any age/identity requirements must be handled by an eligible account owner, with appropriate adult supervision.
- Keep service-role keys, API keys, access tokens, backup passphrases and private case/victim data out of source, logs, artifacts and public storage.
- Public media bucket is only for sanitized final media; encrypted database snapshots use a separate private bucket.
- No paid service, subscription or trial may be enabled without explicit approval.
- Never send private victim evidence or identifying case data to an AI provider whose data handling is not approved.

## Remaining work
1. Obtain a green CI run on the latest `main` commit: lint, compile, tests with PostgreSQL, Node Worker tests and repository scanner.
2. Complete a source-level security review and check the SQL migration, concurrency, retry/idempotency and backup/restore paths.
3. Finish GitHub Actions secret configuration (`DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `BACKUP_ENCRYPTION_PASSPHRASE`) and rerun backup/verification; investigate why the configured `SUPABASE_URL` secret is not visible to workflows.
4. Configure a GitHub App with only required repository permissions and deploy both Cloudflare Workers.
5. Decide whether an optional AI provider is needed after reviewing current free quota and data-retention terms.
6. Connect an eligible Instagram Professional account using official Meta APIs and required permissions.
7. Run live read-only preflight and Dry Run, then one controlled test post with explicit owner approval; verify returned media ID, permalink, and Insights.

Do not claim production readiness, autonomous posting, backup success or live integrations until their respective real-service checks succeed.
