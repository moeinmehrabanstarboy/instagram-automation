from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "cloudflare-deploy.yml"


def _steps():
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return document["jobs"]["deploy"]["steps"]


def test_dashboard_validation_declares_every_optional_meta_variable():
    step = next(item for item in _steps() if item["name"] == "Validate admin dashboard runtime secrets")
    assert {
        "ADMIN_DASHBOARD_TOKEN", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY",
        "INSTAGRAM_USER_ID", "INSTAGRAM_ACCESS_TOKEN", "META_GRAPH_API_VERSION",
    } <= set(step["env"])


def test_dashboard_validation_allows_meta_to_remain_unconfigured():
    step = next(item for item in _steps() if item["name"] == "Validate admin dashboard runtime secrets")
    script = step["run"]
    assert 'if [ -n "${INSTAGRAM_USER_ID:-}${INSTAGRAM_ACCESS_TOKEN:-}${META_GRAPH_API_VERSION:-}" ]; then' in script
    assert 'test -n "${INSTAGRAM_USER_ID:-}"' in script
    assert 'test -n "${INSTAGRAM_ACCESS_TOKEN:-}"' in script
    assert 'test -n "${META_GRAPH_API_VERSION:-}"' in script
    assert 'test -n "$INSTAGRAM_ACCESS_TOKEN"' not in script


def test_worker_deploy_steps_do_not_receive_application_secrets():
    for step in _steps():
        if step["name"] in {"Deploy private admin dashboard", "Deploy daily dispatch worker"}:
            assert "SUPABASE_SERVICE_ROLE_KEY" not in step.get("env", {})
            assert "INSTAGRAM_ACCESS_TOKEN" not in step.get("env", {})
