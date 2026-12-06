# Security Policy

## Reporting

Do not publish secrets, access tokens, private evidence, victims' identifiers, or sensitive child-safety material in GitHub Issues. For a security concern, contact the repository owner privately through GitHub's private vulnerability reporting feature when enabled.

## Rules

- Keep all credentials in GitHub Secrets or provider-side secrets.
- Never store victim data, case attachments, private messages, or identity documents in this public repository.
- Do not upload `.artifacts/`, source excerpts, blocked drafts, or private run output as GitHub Actions artifacts; workflows must keep them ephemeral or in private storage.
- Do not upload sensitive case files to public object storage or send them to generative AI providers.
- Do not expose Supabase service-role credentials to browser code.
- Keep workflow permissions minimal and do not expose secrets to untrusted pull-request code.
- Revoke and rotate any credential that is accidentally exposed.
- Public educational content is the only content eligible for automatic publication in this initial release.

- GitHub Actions performs a dependency vulnerability audit on pushes to `development`, pull requests and a weekly schedule; Dependabot checks Python and GitHub Actions dependencies weekly.
