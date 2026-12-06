from scripts.validate_public_repo import scan_public_repo


def test_public_scan_detects_common_provider_tokens_and_private_key(tmp_path):
    (tmp_path / "app.py").write_text(
        'API_KEY = "' + "A" * 32 + '"\n'
        'token = "ghp_' + "B" * 32 + '"\n'
        '-----BEGIN PRIVATE KEY-----\n' + 'A' * 256 + '\n-----END PRIVATE KEY-----\n',
        encoding="utf-8",
    )
    errors = scan_public_repo(tmp_path)
    assert len(errors) == 1
    assert "app.py" in errors[0]


def test_public_scan_ignores_example_env_and_generated_artifacts(tmp_path):
    (tmp_path / ".env.example").write_text("GEMINI_API_KEY=\n", encoding="utf-8")
    artifacts = tmp_path / ".artifacts"
    artifacts.mkdir()
    (artifacts / "private-draft.txt").write_text('API_KEY = "' + "A" * 32 + '"', encoding="utf-8")
    assert scan_public_repo(tmp_path) == []


def test_public_scan_rejects_real_env_file(tmp_path):
    (tmp_path / ".env").write_text("DATABASE_URL=private", encoding="utf-8")
    assert any("environment file" in issue for issue in scan_public_repo(tmp_path))


def test_public_scan_rejects_private_binary_backup_and_key_files(tmp_path):
    (tmp_path / "database.dump.gpg").write_bytes(b"\x00\x01encrypted private backup")
    (tmp_path / "deployment.pem").write_bytes(b"\x00\x01private key bytes")
    errors = scan_public_repo(tmp_path)
    assert len(errors) == 2
    assert all("private backup or key" in issue for issue in errors)
