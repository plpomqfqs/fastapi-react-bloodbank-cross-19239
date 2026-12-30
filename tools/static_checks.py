"""Static structure checks for the starting workspace and both patches.

Reports the starting source size, duplicated line rate, orphan modules by
import graph reachability from the two entry points, spoiler wording in
the starting workspace, bare word anti cheating patterns in the verifier,
and textual similarity between the reference and alternative patches.
Usage: python3 -B tools/static_checks.py [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import ast
import difflib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "workspace/backend"
FRONTEND_SRC = ROOT / "workspace/frontend/src"

SPOILER_TERMS = [
    "reference.patch", "alt_impl", "oracle", "nop run", "verifier",
    "solve.sh", "partial unique index inside", "begin immediate",
    "reentrant lock", "idempotency-key header is required to pass",
]
BARE_WORD_PATTERNS = [r"\\brequests\\b", r"\\burllib\\b.*forbidden"]


def source_files() -> list[Path]:
    backend = sorted(BACKEND.glob("*.py"))
    frontend = sorted(
        path for path in FRONTEND_SRC.iterdir()
        if path.suffix in (".ts", ".tsx", ".css")
    )
    return backend + frontend


def duplication_rate(files: list[Path]) -> float:
    lines: Counter = Counter()
    total = 0
    for path in files:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if len(stripped) < 4 or stripped in ("}", ")", "]", "};"):
                continue
            lines[stripped] += 1
            total += 1
    duplicated = sum(count - 1 for count in lines.values() if count > 1)
    return round(duplicated / total, 4) if total else 0.0


def backend_orphans() -> list[str]:
    modules = {path.stem: path for path in BACKEND.glob("*.py")}
    graph: dict[str, set[str]] = {}
    for name, path in modules.items():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        graph[name] = imported & set(modules)
    reachable: set[str] = set()
    stack = ["main"]
    while stack:
        current = stack.pop()
        if current in reachable:
            continue
        reachable.add(current)
        stack.extend(graph.get(current, set()))
    return sorted(set(modules) - reachable)


def frontend_orphans() -> list[str]:
    files = {
        path.name: path for path in FRONTEND_SRC.iterdir()
        if path.suffix in (".ts", ".tsx", ".css")
    }
    graph: dict[str, set[str]] = {}
    import_pattern = re.compile(r"""from\s+["']\./([^"']+)["']|import\s+["']\./([^"']+)["']""")
    for name, path in files.items():
        targets = set()
        for match in import_pattern.finditer(path.read_text(encoding="utf-8")):
            target = match.group(1) or match.group(2)
            for candidate in (target, target + ".ts", target + ".tsx"):
                if candidate in files:
                    targets.add(candidate)
        graph[name] = targets
    reachable: set[str] = set()
    stack = ["main.tsx"]
    while stack:
        current = stack.pop()
        if current in reachable:
            continue
        reachable.add(current)
        stack.extend(graph.get(current, set()))
    return sorted(set(files) - reachable)


def spoiler_hits(files: list[Path]) -> list[str]:
    hits = []
    for path in files:
        text = path.read_text(encoding="utf-8").lower()
        for term in SPOILER_TERMS:
            if term in text:
                hits.append(path.relative_to(ROOT).as_posix() + " mentions " + term)
    return hits


def bare_word_hits() -> list[str]:
    hits = []
    for folder in (ROOT / "verifier", ROOT / "tools"):
        for path in sorted(folder.glob("*.py")):
            if path.name == "static_checks.py":
                continue
            text = path.read_text(encoding="utf-8")
            for pattern in BARE_WORD_PATTERNS:
                if re.search(pattern, text):
                    hits.append(path.relative_to(ROOT).as_posix())
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(ROOT / "audit"))
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    files = source_files()
    src_bytes = sum(path.stat().st_size for path in files)
    orphans = backend_orphans() + frontend_orphans()
    spoilers = spoiler_hits(files)
    bare = bare_word_hits()
    reference = (ROOT / "solution/reference.patch").read_text(encoding="utf-8")
    alternative = (ROOT / "solution/alt_impl.patch").read_text(encoding="utf-8")
    similarity = round(
        difflib.SequenceMatcher(None, reference, alternative).ratio(), 4
    )
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "src_files": len(files),
        "src_bytes": src_bytes,
        "duplication_rate": duplication_rate(files),
        "orphan_modules": orphans,
        "spoiler_hits": spoilers,
        "bare_word_pattern_hits": bare,
        "patch_similarity": similarity,
        "reference_patch_bytes": len(reference.encode("utf-8")),
        "alt_patch_bytes": len(alternative.encode("utf-8")),
    }
    ok = (
        report["src_files"] >= 12
        and src_bytes >= 52 * 1024
        and report["duplication_rate"] <= 0.20
        and not orphans
        and not spoilers
        and not bare
        and similarity < 0.45
    )
    report["result"] = "PASS" if ok else "FAIL"
    (out_dir / "static_checks.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
