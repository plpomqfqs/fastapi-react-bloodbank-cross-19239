"""Run the nop, reference, alternative, and negative control matrix.

Each scenario executes in a fresh copy of the repository under a temporary
directory, so the shipped workspace stays in its initial state. Captured
output and exit codes land in audit/ exactly as the runs produced them.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "audit"
PYTHON = os.environ.get("PYTHON_BIN", sys.executable)

NEGATIVE_CONTROLS = [
    {
        "name": "skip_compatibility_gate",
        "description": "Compatibility check disabled in domain.py",
        "edits": [
            (
                "workspace/backend/domain.py",
                "if not abo_rh_compatible(unit, patient_abo, patient_rh):",
                "if False and not abo_rh_compatible(unit, patient_abo, patient_rh):",
            )
        ],
        "tests": [
            "verifier/test_crossmatch_rules.py::test_rh_positive_unit_blocked_for_rh_negative_patient",
            "verifier/test_crossmatch_rules.py::test_abo_incompatible_rbc_blocked",
            "verifier/test_crossmatch_rules.py::test_plasma_direction_is_inverted",
        ],
    },
    {
        "name": "unlocked_double_hold",
        "description": "Partial unique index removed from store.py and held check removed from domain.py",
        "edits": [
            (
                "workspace/backend/store.py",
                "CREATE UNIQUE INDEX one_active_hold_per_unit\n    ON reservations (unit_id) WHERE status = 'RESERVED';",
                "",
            ),
            (
                "workspace/backend/domain.py",
                'if unit["status"] != "AVAILABLE":',
                "if False:",
            ),
        ],
        "tests": [
            "verifier/test_crossmatch_rules.py::test_second_hold_on_same_unit_conflicts",
            "verifier/test_reservation_concurrency.py::test_ten_way_race_for_rare_unit_yields_one_hold",
        ],
    },
    {
        "name": "no_idempotency_or_hold_window",
        "description": "Idempotency replay and 48 hour hold check removed from store.py",
        "edits": [
            (
                "workspace/backend/store.py",
                "if replay is not None:",
                "if False:",
            ),
            (
                "workspace/backend/store.py",
                'if parse_iso(reservation["hold_expires_at"]) <= now:',
                "if False:",
            ),
        ],
        "tests": [
            "verifier/test_crossmatch_rules.py::test_issue_is_idempotent_and_writes_one_custody_row",
            "verifier/test_crossmatch_rules.py::test_hold_window_closes_after_48_hours",
        ],
    },
    {
        "name": "skip_expiry_gate",
        "description": "Expiry check disabled in domain.py",
        "edits": [
            (
                "workspace/backend/domain.py",
                'if parse_iso(unit["expires_at"]) <= now:',
                'if False and parse_iso(unit["expires_at"]) <= now:',
            )
        ],
        "tests": [
            "verifier/test_crossmatch_rules.py::test_expired_unit_reports_403_before_compatibility",
        ],
    },
]


def fresh_copy(base: Path, label: str) -> Path:
    target = base / label
    shutil.copytree(
        ROOT,
        target,
        ignore=shutil.ignore_patterns(
            ".git", "node_modules", "__pycache__", "dist", "audit", ".pytest_cache"
        ),
    )
    return target


def run(command, cwd: Path):
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        command, cwd=cwd, env=env, capture_output=True, text=True, timeout=600
    )
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def pytest_command(tests=None):
    return [PYTHON, "-B", "-m", "pytest"] + (tests or ["verifier"]) + ["-q", "-p", "no:cacheprovider"]


def write_log(name: str, title: str, command, exit_code: int, output: str, expected: str):
    AUDIT.mkdir(exist_ok=True)
    body = "\n".join(
        [
            title,
            "generated_at: " + datetime.now(timezone.utc).isoformat(),
            "command: " + " ".join(command),
            "expected: " + expected,
            "exit_code: " + str(exit_code),
            "",
            output,
            "",
        ]
    )
    (AUDIT / name).write_text(body, encoding="utf-8")
    print(title + " exit_code=" + str(exit_code))


def apply_patch(repo: Path, patch: str):
    code, output = run(["git", "apply", patch], repo)
    if code != 0:
        code, output = run(["patch", "-p1", "--forward", "-i", patch], repo)
    if code != 0:
        raise RuntimeError("patch failed for " + patch + ": " + output[-500:])


def main() -> int:
    global AUDIT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(AUDIT))
    args = parser.parse_args()
    AUDIT = Path(args.out_dir)
    failures = []
    with tempfile.TemporaryDirectory(prefix="bloodbank-matrix-") as tmp:
        base = Path(tmp)

        nop = fresh_copy(base, "nop")
        code, output = run(pytest_command(), nop)
        write_log("nop_result.txt", "Nop run against the initial workspace",
                  pytest_command(), code, output, "nonzero exit, feature tests fail")
        if code == 0:
            failures.append("nop unexpectedly passed")

        oracle = fresh_copy(base, "oracle")
        apply_patch(oracle, "solution/reference.patch")
        code, output = run(pytest_command(), oracle)
        write_log("oracle_result.txt", "Reference solution run",
                  pytest_command(), code, output, "exit 0")
        if code != 0:
            failures.append("reference failed")

        alt = fresh_copy(base, "alt")
        apply_patch(alt, "solution/alt_impl.patch")
        code, output = run(pytest_command(), alt)
        write_log("alt_impl_result.txt", "Alternative implementation run",
                  pytest_command(), code, output, "exit 0")
        if code != 0:
            failures.append("alt_impl failed")

        control_sections = [
            "Negative controls against deliberately broken reference copies",
            "generated_at: " + datetime.now(timezone.utc).isoformat(),
            "",
        ]
        for control in NEGATIVE_CONTROLS:
            repo = fresh_copy(base, "control-" + control["name"])
            apply_patch(repo, "solution/reference.patch")
            for rel, before, after in control["edits"]:
                path = repo / rel
                text = path.read_text(encoding="utf-8")
                if before not in text:
                    raise RuntimeError("control anchor missing in " + rel)
                path.write_text(text.replace(before, after, 1), encoding="utf-8")
            command = pytest_command(control["tests"])
            code, output = run(command, repo)
            verdict = "REJECTED as expected" if code != 0 else "UNEXPECTEDLY PASSED"
            if code == 0:
                failures.append("negative control passed: " + control["name"])
            control_sections.extend(
                [
                    "control: " + control["name"],
                    "description: " + control["description"],
                    "command: " + " ".join(command),
                    "exit_code: " + str(code),
                    "verdict: " + verdict,
                    output,
                    "",
                ]
            )
            print("control " + control["name"] + " exit_code=" + str(code))
        (AUDIT / "negative_controls.txt").write_text(
            "\n".join(control_sections), encoding="utf-8"
        )

    if failures:
        print("MATRIX FAIL: " + "; ".join(failures))
        return 1
    print("MATRIX PASS: nop fails, reference passes, alt passes, "
          + str(len(NEGATIVE_CONTROLS)) + " negative controls rejected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
