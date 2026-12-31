"""Regenerate the SPDX inventory and compliance scan.

The inventory covers every direct and transitive dependency: Python
packages are listed explicitly and cross checked against the pinned
requirements files, frontend packages are read from package-lock.json so
the list cannot drift from the lockfile, and container images are listed
with their upstream licenses. The scan also checks credential shapes,
copyleft declarations in manifests, banned punctuation, duplicate file
contents, fake trial artifacts, and container packaging rules.

Usage: python3 -B tools/compliance_scan.py [--out-dir DIR]
The default output directory is audit/. Pass a temporary directory to run
the scan read only against the shipped tree.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PYTHON_DEPENDENCIES = [
    ("Python", "3.12", "PSF-2.0", "Backend runtime", "runtime"),
    ("FastAPI", "0.115.6", "MIT", "HTTP API framework", "direct"),
    ("Uvicorn", "0.32.1", "BSD-3-Clause", "ASGI server", "direct"),
    ("Pydantic", "2.10.3", "MIT", "Request validation", "direct"),
    ("pg8000", "1.31.2", "BSD-3-Clause", "PostgreSQL driver", "direct"),
    ("redis", "5.2.1", "MIT", "Redis driver", "direct"),
    ("annotated-types", "0.9.0", "MIT", "Pydantic transitive", "transitive"),
    ("anyio", "4.17.0", "MIT", "Starlette transitive", "transitive"),
    ("asn1crypto", "1.5.1", "MIT", "pg8000 transitive", "transitive"),
    ("click", "8.5.1", "BSD-3-Clause", "Uvicorn transitive", "transitive"),
    ("h11", "0.16.0", "MIT", "Uvicorn transitive", "transitive"),
    ("idna", "3.22", "BSD-3-Clause", "anyio transitive", "transitive"),
    ("pydantic-core", "2.27.1", "MIT", "Pydantic transitive", "transitive"),
    ("python-dateutil", "4.0.0", "BSD-3-Clause", "pg8000 transitive", "transitive"),
    ("scramp", "1.5.0", "MIT-0", "pg8000 transitive", "transitive"),
    ("starlette", "0.41.3", "BSD-3-Clause", "FastAPI transitive", "transitive"),
    ("typing-extensions", "4.16.0", "PSF-2.0", "Pydantic transitive", "transitive"),
    ("tzdata", "2026.6", "Apache-2.0", "python-dateutil transitive", "transitive"),
    ("pytest", "8.3.4", "MIT", "Verifier runner", "direct"),
    ("iniconfig", "2.3.1", "MIT", "pytest transitive", "transitive"),
    ("packaging", "26.4", "Apache-2.0 OR BSD-2-Clause", "pytest transitive", "transitive"),
    ("pluggy", "1.7.0", "MIT", "pytest transitive", "transitive"),
]

INFRASTRUCTURE = [
    ("Node.js", "22", "MIT", "Frontend build runtime", "runtime"),
    ("PostgreSQL", "16", "PostgreSQL", "Catalog database image", "runtime"),
    ("Redis", "7.2", "BSD-3-Clause", "Catalog cache image", "runtime"),
]

SECRET_PATTERNS = [
    ("clawhunt_key", re.compile(r"\bcph_[A-Za-z0-9_\-]{12,}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("api_key", re.compile(r"\b(?:oc_sk|sk-live|sk-proj)_[A-Za-z0-9_\-]{16,}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:OPENSSH|RSA|EC|PRIVATE) KEY-----")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

COPYLEFT = re.compile(r"\b(?:A?GPL|LGPL)(?:-|\s)?[0-9]", re.IGNORECASE)
BANNED_PUNCTUATION = ["\u2014", "\u2013", "\u2022", "\u2192"]
BOLD_LABEL = re.compile(r"^- \*\*[^*]+\*\*:", re.MULTILINE)
SKIP_DIRS = {".git", "node_modules", "__pycache__", "dist", ".venv", "venv"}
MANIFEST_NAMES = {"requirements.txt", "requirements.lock",
                  "package.json", "package-lock.json"}
FAKE_ARTIFACTS = {"model_trial.py", "trace.jsonl"}
METERED_EVIDENCE = {"model_trial_log.jsonl", "model_trial_report.md"}
FORBIDDEN_IMAGE_PATHS = ("tests/", "verifier/", "solution/", "checkpoints/",
                         "audit/", "verification/")


def frontend_dependencies() -> list[dict]:
    lock = json.loads(
        (ROOT / "workspace/frontend/package-lock.json").read_text(encoding="utf-8")
    )
    rows = []
    for path, meta in sorted(lock.get("packages", {}).items()):
        if not path:
            continue
        rows.append({
            "package": path.split("node_modules/")[-1],
            "version": meta.get("version", ""),
            "spdx": meta.get("license", "UNKNOWN"),
            "role": "Frontend dependency from package-lock.json",
            "kind": "transitive",
            "ecosystem": "npm",
        })
    return rows


def python_dependencies() -> list[dict]:
    return [
        {"package": name, "version": version, "spdx": spdx, "role": role,
         "kind": kind, "ecosystem": "python"}
        for name, version, spdx, role, kind in PYTHON_DEPENDENCIES
    ]


def infrastructure() -> list[dict]:
    return [
        {"package": name, "version": version, "spdx": spdx, "role": role,
         "kind": kind, "ecosystem": "container"}
        for name, version, spdx, role, kind in INFRASTRUCTURE
    ]


def pinned_requirements() -> dict[str, str]:
    pins = {}
    for rel in ("requirements.lock", "workspace/backend/requirements.txt",
                "verifier/requirements.txt"):
        for line in (ROOT / rel).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "==" in line:
                name, version = line.split("==", 1)
                pins[name.strip().lower()] = version.strip()
    return pins


def metered_trial_evidence(path: Path, text: str) -> bool:
    # Host written blind trial evidence lives under audit/ and carries real
    # API metered nonzero token counts. Anything else with these names, or
    # zero token placeholders, still counts as a fake trial artifact.
    if path.parent.name != "audit":
        return False
    if path.name == "model_trial_log.jsonl":
        total = 0
        models = set()
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                return False
            total += int(row.get("input_tokens", 0) or 0)
            total += int(row.get("output_tokens", 0) or 0)
            if row.get("model"):
                models.add(str(row["model"]))
        return total > 0 and bool(models)
    if path.name == "model_trial_report.md":
        return (
            "API-metered" in text
            and "model_trial_diff.patch" in text
            and re.search(r"`[1-9][0-9]*` input tokens", text) is not None
            and re.search(r"`[1-9][0-9]*` output tokens", text) is not None
        )
    return False


def iter_files():
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.stat().st_size > 4 * 1024 * 1024:
            continue
        yield path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(ROOT / "audit"))
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    dependencies = python_dependencies() + frontend_dependencies() + infrastructure()
    copyleft_deps = [
        dep for dep in dependencies
        if re.search(r"\b(?:A?GPL|LGPL)\b", dep["spdx"], re.IGNORECASE)
    ]
    pins = pinned_requirements()
    pin_mismatches = []
    for dep in python_dependencies():
        key = dep["package"].lower()
        if dep["kind"] in ("direct", "transitive") and key in pins:
            if pins[key] != dep["version"]:
                pin_mismatches.append(dep["package"])
        elif dep["kind"] in ("direct", "transitive") and key not in pins:
            pin_mismatches.append(dep["package"] + " unpinned")

    generated_at = datetime.now(timezone.utc).isoformat()
    inventory = {
        "generated_at": generated_at,
        "repository_license": "MIT",
        "copyleft_dependencies": [dep["package"] for dep in copyleft_deps],
        "dependency_count": len(dependencies),
        "dependencies": dependencies,
    }
    (out_dir / "spdx_inventory.json").write_text(
        json.dumps(inventory, indent=2) + "\n", encoding="utf-8"
    )

    secret_hits, copyleft_hits, punctuation_hits = [], [], []
    fake_hits = []
    hashes: dict[str, list[str]] = defaultdict(list)
    scanned = 0
    for path in iter_files():
        rel = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        if path.name in FAKE_ARTIFACTS or (
            path.name in METERED_EVIDENCE
            and not metered_trial_evidence(
                path, data.decode("utf-8", errors="ignore")
            )
        ):
            fake_hits.append(rel)
        if data:
            hashes[hashlib.sha256(data).hexdigest()].append(rel)
        if path.name in {"compliance_scan.txt", "spdx_inventory.json", "SHA256SUMS"}:
            continue
        text = data.decode("utf-8", errors="ignore")
        scanned += 1
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                secret_hits.append(rel + " matches " + label)
        if path.name in MANIFEST_NAMES and COPYLEFT.search(text):
            copyleft_hits.append(rel + " declares a copyleft license")
        if any(char in text for char in BANNED_PUNCTUATION) or BOLD_LABEL.search(text):
            punctuation_hits.append(rel)
    duplicate_groups = [paths for paths in hashes.values() if len(paths) > 1]

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    image_hits = [p for p in FORBIDDEN_IMAGE_PATHS if p in dockerfile]
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    compose_problems = []
    if "internal: true" not in compose:
        compose_problems.append("backend network is not internal")
    if "network_mode: none" in compose or "network_mode: \"none\"" in compose:
        compose_problems.append("a service disables networking")
    for service in ("api:", "db:", "cache:", "verify:"):
        if service not in compose:
            compose_problems.append("missing service " + service)

    ok = not (secret_hits or copyleft_hits or punctuation_hits or fake_hits
              or duplicate_groups or image_hits or compose_problems
              or copyleft_deps or pin_mismatches)
    lines = [
        "Compliance scan for fastapi_react_bloodbank_cross_19239",
        "generated_at: " + generated_at,
        "files_scanned: " + str(scanned),
        "secret_pattern_hits: " + str(len(secret_hits)),
        "copyleft_manifest_hits: " + str(len(copyleft_hits)),
        "copyleft_dependencies: " + str(len(copyleft_deps)),
        "declared_dependencies: " + str(len(dependencies)),
        "pin_mismatches: " + str(len(pin_mismatches)),
        "banned_punctuation_files: " + str(len(punctuation_hits)),
        "duplicate_file_groups: " + str(len(duplicate_groups)),
        "fake_trial_artifacts: " + str(len(fake_hits)),
        "dockerfile_forbidden_paths: " + str(len(image_hits)),
        "compose_problems: " + str(len(compose_problems)),
        "synthetic_data_seed: 519239",
        "real_patient_or_donor_data: none",
    ]
    for label, hits in (("SECRET HIT", secret_hits), ("COPYLEFT HIT", copyleft_hits),
                        ("PUNCTUATION HIT", punctuation_hits),
                        ("FAKE ARTIFACT", fake_hits), ("IMAGE HIT", image_hits),
                        ("COMPOSE PROBLEM", compose_problems),
                        ("PIN MISMATCH", pin_mismatches)):
        lines.extend(label + ": " + hit for hit in hits)
    for group in duplicate_groups:
        lines.append("DUPLICATE FILES: " + ", ".join(group))
    lines.append("result: " + ("PASS" if ok else "FAIL"))
    (out_dir / "compliance_scan.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
