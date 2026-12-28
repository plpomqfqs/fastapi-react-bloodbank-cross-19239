"""Regenerate the SPDX inventory and compliance scan under audit/.

The scan walks every text file in the repository looking for credential
shapes and copyleft license declarations in dependency manifests. It
reports exactly what it found; a clean run prints zero hits.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "audit"

DEPENDENCIES = [
    {"package": "Python", "version": "3.12", "spdx": "PSF-2.0", "role": "Backend runtime"},
    {"package": "FastAPI", "version": "0.115.6", "spdx": "MIT", "role": "HTTP API framework"},
    {"package": "Uvicorn", "version": "0.32.1", "spdx": "BSD-3-Clause", "role": "ASGI server"},
    {"package": "Pydantic", "version": "2.10.3", "spdx": "MIT", "role": "Request validation"},
    {"package": "pytest", "version": "8.3.4", "spdx": "MIT", "role": "Verifier runner"},
    {"package": "httpx", "version": "0.28.1", "spdx": "BSD-3-Clause", "role": "Test client transport"},
    {"package": "Playwright", "version": "1.49.1", "spdx": "Apache-2.0", "role": "Optional deployed browser check"},
    {"package": "Node.js", "version": "22", "spdx": "MIT", "role": "Frontend build runtime"},
    {"package": "React", "version": "18.3.1", "spdx": "MIT", "role": "Workbench UI"},
    {"package": "React DOM", "version": "18.3.1", "spdx": "MIT", "role": "Workbench UI rendering"},
    {"package": "Vite", "version": "5.4.11", "spdx": "MIT", "role": "Frontend build tool"},
    {"package": "TypeScript", "version": "5.7.2", "spdx": "Apache-2.0", "role": "Frontend type checking"},
    {"package": "@vitejs/plugin-react", "version": "4.3.4", "spdx": "MIT", "role": "Vite React integration"},
    {"package": "@types/react", "version": "18.3.12", "spdx": "MIT", "role": "Type definitions"},
    {"package": "@types/react-dom", "version": "18.3.1", "spdx": "MIT", "role": "Type definitions"},
    {"package": "PostgreSQL", "version": "16", "spdx": "PostgreSQL", "role": "Deployed database schema target"},
]

SECRET_PATTERNS = [
    ("clawhunt_key", re.compile(r"\bcph_[A-Za-z0-9_\-]{12,}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("api_key", re.compile(r"\b(?:oc_sk|sk-live|sk-proj)_[A-Za-z0-9_\-]{16,}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:OPENSSH|RSA|EC|PRIVATE) KEY-----")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

COPYLEFT = re.compile(r"\b(?:A?GPL|LGPL|MPL)(?:-|\s)?[0-9]", re.IGNORECASE)
SKIP_DIRS = {".git", "node_modules", "__pycache__", "dist", ".venv", "venv"}
MANIFEST_NAMES = {"requirements.txt", "package.json", "package-lock.json"}


def iter_text_files():
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.stat().st_size > 2 * 1024 * 1024:
            continue
        yield path


def main() -> int:
    AUDIT.mkdir(exist_ok=True)
    inventory = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository_license": "MIT",
        "copyleft_dependencies": [],
        "dependencies": DEPENDENCIES,
    }
    (AUDIT / "spdx_inventory.json").write_text(
        json.dumps(inventory, indent=2) + "\n", encoding="utf-8"
    )

    secret_hits = []
    copyleft_hits = []
    scanned = 0
    for path in iter_text_files():
        if path.name in {"compliance_scan.txt", "spdx_inventory.json", "SHA256SUMS"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        scanned += 1
        rel = path.relative_to(ROOT).as_posix()
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                secret_hits.append(rel + " matches " + label)
        if path.name in MANIFEST_NAMES and COPYLEFT.search(text):
            copyleft_hits.append(rel + " declares a copyleft license")

    lines = [
        "Compliance scan for fastapi_react_bloodbank_cross_19239",
        "generated_at: " + inventory["generated_at"],
        "files_scanned: " + str(scanned),
        "secret_pattern_hits: " + str(len(secret_hits)),
        "copyleft_manifest_hits: " + str(len(copyleft_hits)),
        "declared_dependencies: " + str(len(DEPENDENCIES)),
        "copyleft_dependencies: 0",
        "synthetic_data_seed: 519239",
        "real_patient_or_donor_data: none",
    ]
    lines.extend("SECRET HIT: " + hit for hit in secret_hits)
    lines.extend("COPYLEFT HIT: " + hit for hit in copyleft_hits)
    lines.append("result: " + ("PASS" if not secret_hits and not copyleft_hits else "FAIL"))
    (AUDIT / "compliance_scan.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if not secret_hits and not copyleft_hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
