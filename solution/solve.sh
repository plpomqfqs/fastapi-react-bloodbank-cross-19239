#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if git apply --check solution/reference.patch 2>/dev/null; then
  git apply solution/reference.patch
else
  patch -p1 --forward < solution/reference.patch
fi
echo "Reference solution applied."
