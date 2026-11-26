from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_BINARY_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".ico"}
FORBIDDEN_TRACKED_NAMES = {".env", ".env.local", ".env.production", "credentials.json"}
PATTERNS = {
    "private key": re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    "populated UiPath client secret": re.compile(
        r"DOCUFLOW_UIPATH_CLIENT_SECRET[ \t]*=[ \t]*[^#\r\n \t]+"
    ),
    "bearer token": re.compile(r"Authorization\s*:\s*Bearer\s+[A-Za-z0-9._~+/=-]{16,}"),
}


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return [ROOT / line for line in result.stdout.splitlines() if line]


def main() -> int:
    findings: list[str] = []
    for path in tracked_files():
        relative = path.relative_to(ROOT)
        if path.name in FORBIDDEN_TRACKED_NAMES:
            findings.append(f"forbidden credential file: {relative}")
            continue
        if path.suffix.lower() in ALLOWED_BINARY_SUFFIXES or not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(content):
                findings.append(f"{label}: {relative}")

    if findings:
        print("Repository safety check failed:")
        for finding in findings:
            print(f"- {finding}")
        return 1
    print("Repository safety check passed: no tracked credentials detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
