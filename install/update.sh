#!/usr/bin/env bash
# Re-install latest skill from git into managed + agent skill dirs
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
REPO_URL="${AGENTIC_BROWSER_REPO:-https://github.com/BrendownFerreira/agentic-browser.git}"
REF="${AGENTIC_BROWSER_REF:-main}"
bash "$ROOT/install.sh" --target all --from "$REPO_URL" --ref "$REF"
