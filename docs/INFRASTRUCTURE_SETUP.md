# Infrastructure setup plan (zero-cost policy)

Last reviewed: 2026-12-06

## Current verified state

| Service | Owner-reported state | Verified deployment state |
|---|---|---|
| Supabase | not_created | No project or database is connected |
| Cloudflare | account_only | No Worker deployment or Cron Trigger is verified |
| AI provider | not_created | No API provider or key is configured |
| Instagram / Meta | not_created | No professional account, app, permission, or publishing token is configured |

The application source import is still incomplete. The repository currently contains bootstrap transfer scaffolding, not the complete application. Do not configure production integrations or enable publishing until the source import is complete and its CI checks pass.

## Zero-cost guardrails
- Do not select a paid plan, enable paid add-ons, enter a payment method, or accept a paid trial.
- Provider accounts and eligibility checks must be handled by an eligible account owner with appropriate adult supervision. Never bypass age restrictions or identity checks.
- Re-check provider pricing and limits before enabling a feature. Free tiers are quota-limited and may change.
- Keep credentials out of Git, issues, logs, screenshots, and chat. Use provider secret stores and GitHub Actions secrets only.
- Never send private victim information, identifying details, credentials, or unverified allegations to an AI provider. Use public, non-sensitive source material only.
- Publishing remains disabled until official API permissions and a manual live preflight have been verified.

## Phase A — Supabase (not started)
1. An eligible account owner creates a project on the Free plan only; do not upgrade or attach paid add-ons.
2. Record the project reference and region in a private setup record, not in this public repository.
3. After the application source has been imported, review its actual migrations and Supabase config before creating or applying a schema.
4. Enable Row Level Security for every exposed table; add least-privilege policies and test anonymous/authenticated access.
5. Create only the private Storage buckets required by the imported application. Do not enable public access for case evidence or user data.
6. Add server-only credentials to the runtime secret store. A Supabase secret key bypasses RLS and must never be exposed in a browser or committed to source control. Use a publishable key only in client-side code where RLS is correctly enforced.
7. Verify migrations, RLS, storage policies, backups/export strategy, and restore procedure before production use.

Free-plan caveats: Supabase currently documents two Free projects per organization, and may pause low-activity Free projects after seven days. Free projects do not provide downloadable database backups. The Free plan is not a guaranteed always-on production service.

## Phase B — Cloudflare (account exists; Worker not verified)
1. Confirm the account remains on Workers Free. Do not upgrade to the paid Workers plan.
2. Wait until the source import identifies the real Worker entry point and Wrangler configuration; do not invent a Worker name, entry point, or bindings.
3. Configure runtime values as Worker secrets (for example, wrangler secret put NAME) and never commit .dev.vars or credentials.
4. Add a Cron Trigger only after queue processing is idempotent, bounded, observable, and safe to retry.
5. Use UTC for schedules. Cloudflare documents that Cron Trigger changes can take up to 15 minutes to propagate; verify the deployed schedule before relying on it.
6. Set conservative batch sizes, timeouts, retry limits, and a hard stop when usage approaches the Free quota.

Workers Free currently documents 100,000 requests/day and 10 ms CPU time per invocation. Cron executions are also subject to platform limits. These quotas may be inadequate for CPU-heavy image generation or large jobs; split long work into small, resumable tasks and check external provider costs separately.

## Phase C — AI provider (not started)
1. Select a provider only after checking current free-tier quotas, age eligibility, data-retention terms, and whether prompts/outputs may be used to improve its services.
2. Implement through the application's provider adapter after source import; keep model and provider selection configurable.
3. Add per-day request/token limits, bounded retries, timeouts, and a kill switch.
4. Restrict prompts to public, non-sensitive information. Never submit victim identities, private messages, credentials, or sensitive evidence.
5. If no provider satisfies zero-cost and data-handling requirements, keep generation disabled and allow manual drafts.

## Phase D — Instagram / Meta (not started)
1. An eligible account owner must establish the account and confirm applicable professional-account and API requirements.
2. Use official Meta APIs only; do not automate browser login or collect passwords.
3. Keep publishing tokens server-side. Validate required permissions, token expiry, media requirements, rate limits, and publishing eligibility.
4. Keep dry-run mode as the default. Do not schedule public posts until the account owner has reviewed the first test content and explicitly enabled publishing.
5. Record the returned media identifier and permalink, and verify that the published item is visible before marking the pipeline healthy.

## Required GitHub secrets
Do not create placeholder secrets. Add only exact names required by the imported application and deployment workflow after reviewing their source.
- Store provider credentials in GitHub Actions Secrets or Cloudflare Worker Secrets.
- Never use repository variables for credentials.
- Restrict workflow permissions to the minimum required.
- Do not expose secrets to workflows triggered by untrusted pull requests.

## Go-live gates
- [ ] Full application source imported and checksum verified
- [ ] GitHub CI passes on main
- [ ] Supabase project created on Free plan and schema reviewed
- [ ] RLS and private Storage policies tested
- [ ] Cloudflare Worker deployed on Free plan
- [ ] Cron tested locally and remotely; schedule propagation verified
- [ ] AI provider terms and quota reviewed; non-sensitive test passes
- [ ] Official Meta API permissions verified
- [ ] Dry-run pipeline passes end-to-end
- [ ] Account owner approves content and explicitly enables a single test publish
- [ ] Publish result, permalink, logs, retry behavior, and kill switch verified

Until all gates pass, report the system as NOT READY for real publishing.