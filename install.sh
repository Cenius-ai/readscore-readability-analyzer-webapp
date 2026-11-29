#!/usr/bin/env bash
# Readscore install: dependencies + schema + demo data. It installs, seeds and EXITS.
# The server is started separately (see README "Run").
set -euo pipefail

cd "$(dirname "$0")"

PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "==> Readscore setup"
echo "    python: $($PYTHON_BIN --version 2>&1)"

echo "==> Upgrading pip tooling"
"$PYTHON_BIN" -m pip install --quiet --upgrade pip setuptools wheel

echo "==> Installing dependencies from requirements.txt"
"$PYTHON_BIN" -m pip install --quiet -r requirements.txt

echo "==> Creating the SQLite schema and seeding the demo account"
"$PYTHON_BIN" -m app.seed

echo "==> Verifying the app imports"
"$PYTHON_BIN" -c "import app, app.main; print('    import ok:', app.__version__)"

cat <<'EOF'

Setup complete. Start the app with:

    python3 app.py                  # http://0.0.0.0:7860

The demo credentials are printed on the sign-in page and listed in README.md.
EOF
