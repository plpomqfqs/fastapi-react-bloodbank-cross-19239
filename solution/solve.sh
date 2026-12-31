#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "${ALT:-0}" = "1" ]; then
  PATCH="solution/alt_impl.patch"
  LABEL="Alternative implementation"
else
  PATCH="solution/reference.patch"
  LABEL="Reference solution"
fi
if git apply --reverse --check "$PATCH" 2>/dev/null; then
  echo "$LABEL already applied."
elif git apply --check "$PATCH" 2>/dev/null; then
  git apply "$PATCH"
  echo "$LABEL applied."
else
  patch -p1 --forward < "$PATCH"
  echo "$LABEL applied."
fi
