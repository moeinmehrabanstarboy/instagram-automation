from pathlib import Path  # noqa: I001


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "cloudflare-deploy.yml"


def _dashboard_validation():
    source = WORKFLOW.read_text(encoding="utf-8")
    marker = "      - name: Validate admin dashboard runtime secrets"
    assert marker in source
    return source.split(marker, 1)[1].split("\n      - name:", 1)[0]


def test_dashboard_validation_declares_every_optional_meta_variable():
    step = _dashboard_validation()
    for name, source in (
        ("INSTAGRAM_USER_ID", "secrets"),
        ("INSTAGRAM_ACCESS_TOKEN", "secrets"),
        ("META_GRAPH_API_VERSION", "vars"),
    ):
        assert f"{name}: ${{{{ {source}.{name} }}}}" in step


def test_dashboard_validation_allows_meta_to_remain_unconfigured():
    script = _dashboard_validation()
    assert (
        'if [ -n "${INSTAGRAM_USER_ID:-}'
        '${INSTAGRAM_ACCESS_TOKEN:-}${META_GRAPH_API_VERSION:-}" ]; then'
    ) in script
    assert 'test -n "${INSTAGRAM_USER_ID:-}"' in script
    assert 'test -n "${INSTAGRAM_ACCESS_TOKEN:-}"' in script
    assert 'test -n "${META_GRAPH_API_VERSION:-}"' in script
    assert 'test -n "$INSTAGRAM_ACCESS_TOKEN"' not in script


def test_worker_deploy_steps_do_not_receive_application_secrets():
    source = WORKFLOW.read_text(encoding="utf-8")
    deploy_steps = source.split("      - name: Deploy daily dispatch worker", 1)[1]
    deploy_steps = deploy_steps.split(
        "      - name: Configure daily dispatcher runtime secrets", 1
    )[0]
    assert "SUPABASE_SERVICE_ROLE_KEY" not in deploy_steps
    assert "INSTAGRAM_ACCESS_TOKEN" not in deploy_steps
