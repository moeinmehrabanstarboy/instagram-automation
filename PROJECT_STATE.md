# PROJECT_STATE — ردپای حقیقت

Last updated: 2026-12-05

## Mission
Build a public-repository, no-VPS content automation system for educational Instagram content about cyber-fraud prevention. Private case information must never be exposed.

## Repository plan
- Repository: `instagram-automation` (Public; creation still pending because the connected GitHub tool does not expose repository creation).
- Development branch: `development`.
- Stable branch: `main`; do not merge to main before local acceptance.

## Architecture
- Python package for research, generation, safety review, rendering, storage and publishing.
- GitHub Actions as compute and CI.
- Cloudflare Worker as external schedule/dispatch trigger.
- Supabase PostgreSQL for state and checkpoints.
- Supabase Storage for public final media only; backup bucket must remain private.
- Gemini provider adapter is optional/configurable; deterministic educational fallback exists.
- Instagram Graph API adapter for carousel and Reels publishing.

## Completed in local workspace
- [x] Initial Python package and strict configuration validation.
- [x] RSS/Atom source discovery with HTTPS-only, standard-port and public-IP controls.
- [x] Safe evergreen topic fallback and bilingual offline educational template packs.
- [x] Gemini content-generation adapter with bounded request size, no proxy/redirect and classified error handling.
- [x] Deterministic privacy/accusation gate, evaluated again before publishing.
- [x] Caption, slide, hashtag and Reel-script quality controls.
- [x] Pillow 1080x1350 carousel image renderer.
- [x] ffmpeg-based 1080x1920 MP4/H.264 Reel renderer with AAC audio and ffprobe validation.
- [x] PostgreSQL schema covering sources, topics, cases/evidence, content, media, queue, logs, analytics, checkpoints, usage and audit records.
- [x] Supabase Storage adapter with public-bucket verification, media magic-byte validation and idempotent POST upsert.
- [x] Instagram Graph API carousel and Reel publishing adapter; uncertain publish results are quarantined for reconciliation.
- [x] Durable run IDs, stage checkpoints, bounded retries and stale/failed-run recovery.
- [x] PostgreSQL analytics snapshots keyed by external media ID and metric; repeat collection is idempotent.
- [x] Application usage counters for AI requests, Storage bytes/assets and published media.
- [x] Read-only deployment preflight for PostgreSQL, Storage and Meta account access.
- [x] Protected Cloudflare admin dashboard exposing operational aggregates only, with security/no-index headers.
- [x] Cloudflare scheduled dispatcher (Europe/Berlin), authenticated manual trigger, GitHub App JWT support and failure alerts.
- [x] GitHub Actions for CI, content pipeline, recovery, preflight, Cloudflare deploy, encrypted database backup, backup verification and security audits.
- [x] Encrypted private backup bucket workflow, checksum verification and restore-to-empty-target guard.
- [x] Privacy-safe failure notifications with metadata-only payloads.
- [x] Public-repository scanner for secrets, environment files, private binaries and backup/key artifacts.
- [x] `.gitignore`, `SECURITY.md`, `CONTRIBUTING.md`, PR template, operations runbook and `AGENTS.md` resume protocol.
- [x] `PROJECT_STATE.md` checkpoint updated with actual QA results and external blockers.

## Final local QA results (2026-12-05)
- Python compile check: PASS (`python -m compileall -q src scripts tests`).
- Python unit/config/workflow tests: PASS — 158 passed.
- PostgreSQL integration test: SKIPPED — `TEST_DATABASE_URL` is not configured; no local `psql` executable or `psycopg` package is present in this environment.
- Python coverage: 65% statement coverage across the application modules; low-coverage paths include PostgreSQL data operations and end-to-end publishing, which require external services.
- Cloudflare Worker syntax: PASS for both Workers (`node --check`).
- Cloudflare Worker tests: PASS — 16 passed.
- Public repository secret scanner: PASS.
- Ruff lint: NOT RUN — `ruff` is not installed and package installation was blocked because this execution environment has no network/DNS access. CI installs Ruff from `.[dev]` when a GitHub runner is available.
- GitHub Actions execution: NOT RUN — repository has not yet been created/pushed.

## Not completed / externally blocked
- [ ] Create public GitHub repository `instagram-automation` (manual creation needed; connected GitHub tools cannot create repositories).
- [ ] Initialize/push this project to `development`; set `development` as the repository default branch. Keep `main` unchanged.
- [ ] Create Supabase project, private backup bucket and public final-media bucket; apply migration.
- [ ] Configure GitHub Secrets/Variables and deploy Cloudflare Workers.
- [ ] Configure Meta app, Professional Instagram account, linked Page and publishing permissions.
- [ ] Execute live preflight and one controlled test publish with the authorized account.
- [ ] Execute PostgreSQL migration/integration and end-to-end tests against real services.
- [ ] Validate actual free-tier quotas and zero-cost operation for the selected accounts.
- [ ] Run Ruff and GitHub Actions on GitHub runners.

## Last local checkpoint
- Stage: v1 feature implementation completed locally; final QA was run and defects found were corrected.
- Python tests: 158 passed, 1 PostgreSQL integration test skipped because no database test connection is configured.
- Worker tests: 16 passed; public repository scanner passed; compile and JS syntax checks passed.
- Ruff was not available locally; installation failed due lack of network/DNS.
- Local Git repository/branch: not initialized; no commit yet.
- Remote GitHub repository: not created; no push or commit on GitHub.
- Exact next step: create the public, empty GitHub repository `instagram-automation`; then transfer/push this workspace on `development`, set it as default, configure external providers, run GitHub CI and live preflight, then make one controlled test post. Keep `main` untouched.

## Progress
- Local v1 implementation: approximately 95% complete.
- End-to-end operational readiness: approximately 70% until the repository, database, Cloudflare and Meta credentials are configured and a controlled real publication succeeds.
- Do not claim that content is being published until the live publish test succeeds.
