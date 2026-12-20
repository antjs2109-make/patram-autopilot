#!/usr/bin/env bash
# Run the Playwright browser E2E test (starts a real uvicorn server on a free port).
# On sandboxes where Chromium system libraries were staged locally (libnspr4, libnss3, ...),
# point LD_LIBRARY_PATH at them; override with PATRAM_CHROMIUM_LIB_DIR if needed.
set -euo pipefail
cd "$(dirname "$0")/.."
LIB_DIR="${PATRAM_CHROMIUM_LIB_DIR:-/workspace/.local/aptlibs/root/usr/lib/x86_64-linux-gnu}"
if [ -d "$LIB_DIR" ]; then
  export LD_LIBRARY_PATH="$LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
exec python3 -m pytest tests/test_e2e_playwright.py -q "$@"
