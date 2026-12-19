#!/usr/bin/env bash
# One-click launcher for the Power Automate demo-case generator.
# Double-click "DemoCases.desktop" (or run this file) to pop a terminal with
# three fresh demo cases.

set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")" || exit 1

if [ -x .venv/bin/python ]; then
    PY=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PY="python3"
else
    echo "Python 3 was not found. Create the venv first:" >&2
    echo "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
    echo
    read -r -p "Press Enter to close..."
    exit 1
fi

"$PY" -m app.demo_cases

echo
read -r -p "Press Enter to close..."
