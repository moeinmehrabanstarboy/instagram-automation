from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_PATTERNS = [
    re.compile(
        r"(?i)(?:api[_-]?key|access[_-]?token|service[_-]?role[_-]?key|client[_-]?secret|"
        r"private[_-]?key|password)[ \t]*[:=][ \t]*['\"]?(?!YOUR_|CHANGE_ME|REPLACE_ME)[A-Za-z0-9_./+\-=]{24,}['\"]?"
    ),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[ \t\r\n]+[A-Za-z0-9+/=\r\n]{200,}?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"https://hooks\.slack\.com/services/[A-Z0-9/]{20,}"),
    re.compile(r"\bEA[A-Za-z0-9]{40,}\b"),
]
IGNORED = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".artifacts",
    "node_modules", ".wrangler", "dist", "build", "htmlcov",
}
PRIVATE_BINARY_SUFFIXES = {".dump", ".gpg", ".pem", ".key", ".p12", ".pfx", ".crt", ".cer", ".backup"}


def scan_public_repo(root: Path = ROOT) -> list[str]:
    """Return paths containing likely committed credentials; this is heuristic only."""
    errors: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file() or any(part in IGNORED for part in path.relative_to(root).parts):
            continue
        relative = path.relative_to(root)
        if path.name == ".env" or path.name.startswith(".env.") and path.name != ".env.example":
            errors.append(f"Potential environment file committed: {relative}")
            continue
        if path.suffix.casefold() in PRIVATE_BINARY_SUFFIXES or path.name.casefold().endswith(".sql.gz"):
            errors.append(f"Potential private backup or key file committed: {relative}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            errors.append(f"Potential secret pattern found in {relative}")
    return errors


def main() -> int:
    errors = scan_public_repo()
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("Public repository secret scan passed (heuristic; not a substitute for provider scanning).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
