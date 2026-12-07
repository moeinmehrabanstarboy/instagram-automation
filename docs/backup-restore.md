# Verify and restore the private PostgreSQL backup

The scheduled backup workflow uploads an AES-256 encrypted custom-format PostgreSQL dump and its SHA-256 checksum to the **private** Supabase Storage bucket. Each snapshot uses an immutable, timestamped object name. The small `latest.json` manifest is updated only after both objects upload successfully, so an interrupted upload does not replace the pointer to the previous valid backup. The previous snapshot pair is deleted only after the new manifest is committed; if cleanup fails, the current backup remains valid and an older encrypted pair may remain as an orphan. Never make this bucket public and never commit the passphrase or downloaded dump.

## Verify the newest backup (does not connect to or modify PostgreSQL)

Install Python 3.11+, GnuPG and PostgreSQL client tools (`pg_dump`, `pg_restore`, and `psql`). Then set these environment variables in a trusted local shell or a protected CI environment:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_BACKUP_BUCKET` (optional; defaults to `truth-trail-private-backups`)
- `BACKUP_ENCRYPTION_PASSPHRASE` (at least 32 random characters)

Run:

```bash
python scripts/backup_tool.py verify
```

The command downloads `latest.json`, validates its object names, fetches the two referenced private objects over HTTPS, verifies SHA-256, decrypts into a temporary directory with restrictive permissions, and checks the PostgreSQL custom archive table of contents. It does not print credentials or dump contents and removes the temporary files on exit.

The scheduled creation workflow applies the same 500 MiB encrypted-file limit used by this verifier. Before it uploads a candidate or changes `latest.json`, it decrypts the new file locally and runs `pg_restore --list`. If the file is too large, cannot be decrypted, or is not a valid custom-format PostgreSQL archive, the workflow stops while leaving the previous `latest.json` pointer and snapshot pair untouched. The Supabase Service Role key and project URL are removed from the `pg_dump` and GPG subprocess environments; the upload step reads them only from a mode-600 temporary curl configuration.

## Restore into a newly created, empty PostgreSQL database

**Do not restore over the live production database as a first recovery step.** Create a separate empty PostgreSQL database, preferably a separate Supabase project, and confirm the target is empty. Set the following additional variables:

- `DATABASE_URL`: source database URL used by this project; the tool compares host, port and database name to prevent restoring over the source.
- `RESTORE_DATABASE_URL`: PostgreSQL URL for the empty target, with `sslmode=require` or stronger and a username/password.
- `RESTORE_CONFIRM=I_HAVE_VERIFIED_THE_EMPTY_TARGET`: explicit acknowledgement that the target is empty and is the intended destination.

Then run:

```bash
python scripts/backup_tool.py restore
```

Before downloading/decrypting the archive into the target, the tool checks every known application table in the target `public` schema using `psql`. If any such table contains a row, or if emptiness cannot be verified, restore stops. The script uses `PGPASSWORD` in the subprocess environment rather than putting the database password in command-line arguments. Restore uses `--no-owner --no-acl --exit-on-error`; it does not issue `--clean` or drop existing objects. A failed restore can leave a partially populated target, so discard that test target and create a fresh empty database before trying again. The guard checks application tables rather than unrelated Supabase-managed tables; keep using a newly created empty database/project for recovery drills.

## Important operational notes

- Keep `BACKUP_ENCRYPTION_PASSPHRASE` outside GitHub and Supabase. Store it in an independent password manager or another secure offline location; losing it makes backups unrecoverable.
- The workflow maintains one current `latest.json` pointer and normally retains only the current encrypted snapshot pair. Cleanup can leave an older orphan pair if the Storage delete request fails; inspect bucket usage periodically. This is not point-in-time retention. For stronger recovery objectives, add a tested retention policy and periodic restore drills before relying on this for production.
- Backups are encrypted before upload, but the Supabase service-role key and database URL remain highly sensitive secrets.
- Do not upload decrypted dumps, private evidence, victim reports, or personal data into GitHub Actions artifacts.


## Restore safety

- Restore مقصد را در صورت وجود حتی یک جدول کاربردی قبلی رد می‌کند؛ صرف خالی‌بودن ردیف‌ها کافی نیست.
- اجرای `pg_restore` با `--single-transaction` انجام می‌شود تا خطا باعث باقی‌ماندن Restore نیمه‌کاره نشود.
