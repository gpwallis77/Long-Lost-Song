#!/bin/bash
# Copies your working .venv + Apple Python runtime into the app bundle (BUILD only).
set -e

DEST="$1"
SOURCE="$2"

if [ -z "$DEST" ] || [ -z "$SOURCE" ]; then
  echo "Usage: bundle-local-venv.sh <app-resources-dir> <project-root>"
  exit 1
fi

if [ ! -d "$SOURCE/.venv" ]; then
  echo "ERROR: No .venv found in your project."
  echo "Run SETUP-FIRST.command once, then run BUILD-APP.command again."
  exit 1
fi

CLT_FRAME="/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework"
if [ ! -d "$CLT_FRAME" ]; then
  echo "ERROR: Python not found on your Mac."
  echo "Run this in Terminal, then try again:"
  echo "  xcode-select --install"
  exit 1
fi

RUNTIME="$DEST/.runtime"
PY_VERSION="3.9"

echo "Copying Python runtime into the bundle..."
rm -rf "$RUNTIME"
mkdir -p "$RUNTIME"
ditto "$CLT_FRAME" "$RUNTIME/Python3.framework"

echo "Copying your installed packages (.venv) — this may take a few minutes..."
rm -rf "$DEST/.venv"
rsync -a \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  "$SOURCE/.venv/" "$DEST/.venv/"

FRAMEWORK_PYTHON="$RUNTIME/Python3.framework/Versions/$PY_VERSION/bin/python3"
if [ ! -x "$FRAMEWORK_PYTHON" ]; then
  FRAMEWORK_PYTHON="$RUNTIME/Python3.framework/Versions/Current/bin/python3"
fi

if [ ! -x "$FRAMEWORK_PYTHON" ]; then
  echo "ERROR: Could not find bundled Python inside the copied framework."
  exit 1
fi

echo "Making Python paths portable..."
ln -sf "../../.runtime/Python3.framework/Versions/$PY_VERSION/bin/python3" "$DEST/.venv/bin/python3"
if [ -e "$DEST/.venv/bin/python3.9" ]; then
  ln -sf "../../.runtime/Python3.framework/Versions/$PY_VERSION/bin/python3" "$DEST/.venv/bin/python3.9"
fi

cat > "$DEST/.venv/pyvenv.cfg" <<EOF
home = $DEST/.runtime/Python3.framework/Versions/$PY_VERSION/bin
include-system-site-packages = false
version = $PY_VERSION.6
EOF

mkdir -p "$DEST/instance"

echo "Verifying bundled Python..."
"$DEST/.venv/bin/python" -c "import flask, whisper; print('Bundled Python OK.')"

echo "Bundled Python + packages ready."
