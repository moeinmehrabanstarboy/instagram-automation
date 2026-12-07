import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_ci_workflow_has_no_publish_secrets_or_privileged_pull_request_trigger():
    workflow = yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert "pull_request" in workflow["on"]
    assert workflow["permissions"]["contents"] == "read"
    ci_text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    import re
    referenced_secrets = re.findall(r"secrets\.([A-Z0-9_]+)", ci_text)
    assert referenced_secrets == ["NOTIFICATION_WEBHOOK_URL"]
    assert all(f"secrets.{name}" not in ci_text for name in (
        "DATABASE_URL", "INSTAGRAM_ACCESS_TOKEN", "SUPABASE_SERVICE_ROLE_KEY",
        "GEMINI_API_KEY", "META_APP_SECRET",
    ))


def test_content_workflow_runs_only_from_schedule_or_manual_dispatch():
    workflow = yaml.load(
        (ROOT / ".github/workflows/content-pipeline.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert "schedule" in workflow["on"]
    assert workflow["on"]["schedule"][0]["cron"] == "53 7 * * *"
    assert "workflow_dispatch" in workflow["on"]
    assert workflow["jobs"]["run-content-pipeline"]["steps"][0]["with"]["ref"] == "main"


def test_publishing_workflows_scope_secrets_to_required_steps():
    workflow_specs = {
        "content-pipeline.yml": {
            "provider_steps": {
                "Apply database migrations (read-only status)",
                "Preflight live publishing services",
                "Run with bounded retries and checkpoint recovery",
                "Collect configured Instagram metrics",
                "Send a privacy-safe failure notification",
            },
        },
        "recovery.yml": {
            "provider_steps": {
                "Apply database migrations (read-only status)",
                "Preflight live publishing services",
                "Resume one eligible run",
                "Send a privacy-safe failure notification",
            },
        },
        "preflight.yml": {
            "provider_steps": {
                "Check live PostgreSQL, Supabase Storage and Meta account (read-only)",
                "Send a privacy-safe failure notification",
            },
        },
        "cloudflare-deploy.yml": {
            "provider_steps": {
                "Validate Cloudflare credentials",
                "Validate daily dispatcher runtime secrets",
                "Validate admin dashboard runtime secrets",
                "Deploy daily dispatch worker",
                "Deploy private admin dashboard",
                "Configure daily dispatcher runtime secrets",
                "Configure admin dashboard runtime secrets",
                "Send a privacy-safe failure notification",
            },
        },
    }
    for filename, spec in workflow_specs.items():
        path = ROOT / ".github/workflows" / filename
        workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        # Provider credentials must never be inherited by every action and shell step.
        for value in workflow.get("env", {}).values():
            assert "secrets." not in str(value)
        for job in workflow.get("jobs", {}).values():
            for value in job.get("env", {}).values():
                assert "secrets." not in str(value)
            steps = job["steps"]
            allowed_secret_steps = spec["provider_steps"]
            for step in steps:
                secret_values = [
                    value for value in step.get("env", {}).values()
                    if "secrets." in str(value)
                ]
                if secret_values:
                    assert step.get("name") in allowed_secret_steps
                if step.get("name", "").lower().startswith(("install", "set up", "checkout")):
                    assert not secret_values
        assert spec["provider_steps"].issubset({step.get("name") for job in workflow["jobs"].values() for step in job["steps"]})

    # Enforce the no-inherited-secrets rule for every workflow, not only the
    # workflows which have additional provider-specific scope assertions.
    for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
        workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        for value in workflow.get("env", {}).values():
            assert "secrets." not in str(value), path.name
        for job_name, job in workflow.get("jobs", {}).items():
            for value in job.get("env", {}).values():
                assert "secrets." not in str(value), f"{path.name}:{job_name}"

def test_readme_tables_do_not_contain_escaped_newline_text():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "\\n" not in readme
    assert "| `SUPABASE_SERVICE_ROLE_KEY` |" in readme
    assert "| `BACKUP_ENCRYPTION_PASSPHRASE` |" in readme



def test_github_workflows_use_node24_compatible_action_majors():
    workflow_dir = ROOT / ".github/workflows"
    for path in sorted(workflow_dir.glob("*.yml")):
        content = path.read_text(encoding="utf-8")
        assert "actions/checkout@v4" not in content, path.name
        assert "actions/setup-python@v5" not in content, path.name
        assert "actions/setup-node@v4" not in content, path.name




def test_cloudflare_deploy_syncs_runtime_secrets_via_stdin():
    workflow = yaml.load(
        (ROOT / ".github/workflows/cloudflare-deploy.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    steps = workflow["jobs"]["deploy"]["steps"]
    daily = next(step for step in steps if step.get("name") == "Configure daily dispatcher runtime secrets")
    dashboard = next(step for step in steps if step.get("name") == "Configure admin dashboard runtime secrets")
    daily_script = daily["run"]
    dashboard_script = dashboard["run"]

    for name, secret_name in (
        ("GITHUB_APP_ID", "TRUTH_TRAIL_GITHUB_APP_ID"),
        ("GITHUB_INSTALLATION_ID", "TRUTH_TRAIL_GITHUB_INSTALLATION_ID"),
        ("GITHUB_APP_PRIVATE_KEY", "TRUTH_TRAIL_GITHUB_APP_PRIVATE_KEY"),
        ("MANUAL_TRIGGER_TOKEN", "MANUAL_TRIGGER_TOKEN"),
    ):
        assert f"secrets.{secret_name}" in str(daily["env"][name])
        assert f"wrangler secret put \"$name\"" in daily_script
    assert daily["env"]["GITHUB_REPOSITORY"] == "${{ github.repository }}"
    assert "printf '%s' \"${!name}\" | wrangler secret put" in daily_script
    assert "NOTIFICATION_WEBHOOK_URL" in daily["env"]
    assert "echo \"$GITHUB_APP_PRIVATE_KEY\"" not in daily_script

    for name in (
        "ADMIN_DASHBOARD_TOKEN", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY",
        "INSTAGRAM_USER_ID", "INSTAGRAM_ACCESS_TOKEN",
    ):
        assert f"secrets.{name}" in str(dashboard["env"][name])
        assert f"wrangler secret put \"$name\"" in dashboard_script
    assert "META_GRAPH_API_VERSION" in dashboard["env"]
    assert "SUPABASE_MEDIA_BUCKET" in dashboard["env"]
    assert "printf '%s' \"${!name}\" | wrangler secret put" in dashboard_script
    assert "echo \"$SUPABASE_SERVICE_ROLE_KEY\"" not in dashboard_script

def test_cloudflare_workers_have_valid_toml_and_daily_schedule():
    for path in [
        ROOT / "cloudflare/workers/daily-dispatch/wrangler.toml",
        ROOT / "cloudflare/workers/admin-dashboard/wrangler.toml",
    ]:
        config = tomllib.loads(path.read_text(encoding="utf-8"))
        assert config["name"].startswith("truth-trail-")
    dispatcher = tomllib.loads(
        (ROOT / "cloudflare/workers/daily-dispatch/wrangler.toml").read_text(encoding="utf-8")
    )
    assert dispatcher["triggers"]["crons"]


def test_ci_runs_cloudflare_worker_tests_and_uses_node_22():
    workflow = yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    steps = workflow["jobs"]["test"]["steps"]
    combined = "\n".join(step.get("run", "") for step in steps)
    assert "node --test tests/cloudflare_workers.test.mjs" in combined
    assert any(step.get("with", {}).get("node-version") == "22" for step in steps)


def test_recovery_workflow_is_scheduled_and_shares_publish_concurrency():
    workflow = yaml.load(
        (ROOT / ".github/workflows/recovery.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert "schedule" in workflow["on"]
    assert workflow["concurrency"]["group"] == "truth-trail-publishing"
    assert workflow["jobs"]["recover"]["steps"][0]["with"]["ref"] == "main"
    assert "truth-trail recover" in "\n".join(
        step.get("run", "") for step in workflow["jobs"]["recover"]["steps"]
    )


def test_database_backup_workflow_encrypts_before_private_upload():
    workflow = yaml.load(
        (ROOT / ".github/workflows/database-backup.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert "schedule" in workflow["on"]
    steps = workflow["jobs"]["backup"]["steps"]
    script = "\n".join(step.get("run", "") for step in steps)
    workflow_text = (ROOT / ".github/workflows/database-backup.yml").read_text(encoding="utf-8")
    assert "pg_dump" in script
    assert "--symmetric --cipher-algo AES256" in script
    assert "truth-trail-private-backups" in workflow_text
    assert "BACKUP_ENCRYPTION_PASSPHRASE" in workflow_text
    assert "x-upsert: true" in script
    assert "MAX_ENCRYPTED_BYTES=$((500 * 1024 * 1024))" in script
    assert "--output \"$TMP_DIR/verified.dump\" --decrypt" in script
    assert "pg_restore --list \"$TMP_DIR/verified.dump\" >/dev/null" in script
    assert script.index("pg_restore --list \"$TMP_DIR/verified.dump\"") < script.index("OLD_STATUS=")
    assert script.index("unset SUPABASE_SERVICE_ROLE_KEY SUPABASE_URL") < script.index("pg_dump --format=custom")
    assert 'BASE_URL="${SUPABASE_BASE_URL}/storage/v1/object"' in script
    assert script.index("unset PGPASSWORD PGHOST PGPORT PGUSER PGDATABASE PGSSLMODE PGCONNECT_TIMEOUT") < script.index("gpg --batch")
    assert 'python - <<\'PY\' > "$TMP_DIR/pg.env"' in script
    assert 'source "$TMP_DIR/pg.env"' in script
    assert "permissions:" in workflow_text and "contents: read" in workflow_text


def test_cloudflare_primary_and_github_fallback_schedules_are_offset():
    dispatcher = tomllib.loads(
        (ROOT / "cloudflare/workers/daily-dispatch/wrangler.toml").read_text(encoding="utf-8")
    )
    workflow = yaml.load(
        (ROOT / ".github/workflows/content-pipeline.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert dispatcher["triggers"]["crons"] == ["17 * * * *"]
    assert dispatcher["vars"]["TIMEZONE"] == "Europe/Berlin"
    assert workflow["on"]["schedule"][0]["cron"] == "53 7 * * *"
    assert "main" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_content_pipeline_does_not_upload_public_artifacts():
    workflow = Path(".github/workflows/content-pipeline.yml").read_text(encoding="utf-8")
    assert "actions/upload-artifact" not in workflow
    assert "not uploaded as public workflow artifacts" in workflow.lower()
    recovery = (ROOT / ".github/workflows/recovery.yml").read_text(encoding="utf-8")
    assert "actions/upload-artifact" not in recovery


def test_backup_verification_is_weekly_and_checks_integrity_without_restore():
    workflow = yaml.load(
        (ROOT / ".github/workflows/backup-verify.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert workflow["on"]["schedule"][0]["cron"] == "41 2 * * 1"
    assert "python scripts/backup_tool.py verify" in "\n".join(
        step.get("run", "") for step in workflow["jobs"]["verify"]["steps"]
    )
    assert "restore" not in " ".join(
        step.get("run", "") for step in workflow["jobs"]["verify"]["steps"]
    )


def test_backup_workflow_uses_environment_password_not_database_url_argument():
    workflow = (ROOT / ".github/workflows/database-backup.yml").read_text(encoding="utf-8")
    assert "PGPASSWORD" in workflow
    assert "--dbname \"$PGDATABASE\"" in workflow
    assert 'pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL"' not in workflow
    assert ".public == false" in workflow


def test_all_github_workflow_shell_scripts_have_valid_bash_syntax():
    if not shutil.which("bash"):
        pytest.skip("bash is unavailable on this platform")

    for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
        workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        for job_name, job in workflow.get("jobs", {}).items():
            for index, step in enumerate(job.get("steps", []), start=1):
                script = step.get("run")
                if not script:
                    continue
                result = subprocess.run(
                    ["bash", "-n"],
                    input=script,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                assert result.returncode == 0, (
                    f"{path.relative_to(ROOT)} job={job_name} step={index}: {result.stderr}"
                )


def test_dependency_security_workflow_is_scheduled_and_secret_free():
    workflow = yaml.load(
        (ROOT / ".github/workflows/security-audit.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert workflow["on"]["schedule"][0]["cron"] == "19 4 * * 6"
    commands = "\n".join(step.get("run", "") for step in workflow["jobs"]["dependency-audit"]["steps"])
    assert "pip-audit" in commands
    assert "validate_public_repo.py" in commands
    assert workflow["permissions"]["contents"] == "read"


def test_dependabot_updates_python_and_github_actions_weekly():
    config = yaml.load((ROOT / ".github/dependabot.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    ecosystems = {item["package-ecosystem"]: item for item in config["updates"]}
    assert ecosystems["pip"]["schedule"]["interval"] == "weekly"
    assert ecosystems["github-actions"]["schedule"]["interval"] == "weekly"


def test_automated_workflows_send_privacy_safe_failure_notifications():
    for workflow_name in ("content-pipeline.yml", "recovery.yml"):
        workflow_text = (ROOT / ".github/workflows" / workflow_name).read_text(encoding="utf-8")
        workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
        steps = workflow["jobs"]["run-content-pipeline" if workflow_name == "content-pipeline.yml" else "recover"]["steps"]
        notify_step = next(step for step in steps if step.get("name") == "Send a privacy-safe failure notification")
        assert "failure()" in notify_step["if"]
        assert "notify_workflow_failure.py" in notify_step["run"]
        notifier = (ROOT / "scripts/notify_workflow_failure.py").read_text(encoding="utf-8")
        assert "GITHUB_RUN_ID" in notifier and "GITHUB_RUN_ATTEMPT" in notifier
        assert "content" not in notify_step["run"].lower()
        assert "NOTIFICATION_WEBHOOK_URL" in workflow_text


def test_manual_live_preflight_is_read_only_and_forces_dry_run():
    workflow_text = (ROOT / ".github/workflows/preflight.yml").read_text(encoding="utf-8")
    workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
    assert "workflow_dispatch" in workflow["on"]
    assert workflow["permissions"]["contents"] == "read"
    assert workflow["env"]["PUBLISH_ENABLED"] == "false"
    assert workflow["env"]["DRY_RUN"] == "true"
    commands = "\n".join(
        step.get("run", "") for step in workflow["jobs"]["preflight"]["steps"]
    )
    assert "truth-trail preflight --remote" in commands
    assert "media_publish" not in commands
    assert "truth-trail run" not in commands



def test_database_migration_workflow_is_manual_and_requires_confirmation():
    workflow_path = ROOT / ".github/workflows/database-migrate.yml"
    workflow = yaml.load(workflow_path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert "workflow_dispatch" in workflow["on"]
    assert workflow["permissions"]["contents"] == "read"
    assert workflow["jobs"]["migrate"]["if"] == "${{ github.ref == 'refs/heads/main' }}"
    assert workflow["on"]["workflow_dispatch"]["inputs"]["confirm_apply"]["default"] == "false"
    assert workflow["on"]["workflow_dispatch"]["inputs"]["backup_verified"]["default"] == "false"
    steps = workflow["jobs"]["migrate"]["steps"]
    names = [step["name"] for step in steps]
    assert names.index("Read migration status (no database writes)") < names.index("Apply pending migrations")
    apply_step = next(step for step in steps if step["name"] == "Apply pending migrations")
    assert "inputs.confirm_apply" in apply_step["if"]
    assert "inputs.backup_verified" in apply_step["if"]
    assert apply_step["run"] == "truth-trail migrate --apply"
    assert apply_step["env"]["MIGRATION_APPLY_APPROVED"] == "true"
    assert "DATABASE_URL" in apply_step["env"]
    validation_step = next(step for step in steps if step["name"] == "Validate secure PostgreSQL configuration")
    status_step = next(step for step in steps if step["name"] == "Read migration status (no database writes)")
    assert "DATABASE_URL" in validation_step["env"]
    assert "DATABASE_URL" in status_step["env"]
    assert "DATABASE_URL" not in workflow["jobs"]["migrate"]["env"]
    guard_step = next(step for step in steps if step["name"] == "Require backup verification acknowledgement")
    assert "backup_verified" in guard_step["env"]["BACKUP_VERIFIED"]
    checkout_step = next(step for step in steps if step["name"] == "Checkout main")
    assert checkout_step["with"]["ref"] == "main"
    verify_step = next(step for step in steps if step["name"] == "Verify the current encrypted backup before applying")
    assert "inputs.confirm_apply" in verify_step["if"]
    assert "inputs.backup_verified" in verify_step["if"]
    assert verify_step["run"] == "python scripts/backup_tool.py verify"
    assert "SUPABASE_SERVICE_ROLE_KEY" in verify_step["env"]
    assert "BACKUP_ENCRYPTION_PASSPHRASE" in verify_step["env"]
    assert "DATABASE_URL" not in verify_step["env"]
    assert "SUPABASE_SERVICE_ROLE_KEY" not in workflow["jobs"]["migrate"]["env"]
    install_step = next(step for step in steps if step["name"] == "Install PostgreSQL backup verification tools")
    assert steps.index(install_step) < steps.index(verify_step) < steps.index(apply_step)
    workflow_text = workflow_path.read_text(encoding="utf-8")
    assert "sslmode" in workflow_text
