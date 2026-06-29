#!/bin/bash
set -e
cd "$(dirname "$0")"

echo "=========================================="
echo "  Long Lost Song — First-time setup"
echo "=========================================="
echo ""

if ! xcode-select -p &>/dev/null; then
  echo "Installing Apple Command Line Tools..."
  echo "Click Install in the dialog, wait until done, then run this again."
  xcode-select --install
  read -p "Press Enter after install finishes..."
  exit 0
fi

if ! command -v brew &>/dev/null; then
  echo "Homebrew is required. Install from https://brew.sh then run this again."
  open "https://brew.sh"
  read -p "Press Enter to close..."
  exit 1
fi

if ! command -v ffmpeg &>/dev/null; then
  echo "Installing ffmpeg..."
  brew install ffmpeg
fi

echo ""
PYTHON=$(command -v python3)
echo "Using: $PYTHON ($($PYTHON --version 2>&1))"
echo ""

if [ -d ".venv" ]; then
  echo "Removing old environment (will recreate)..."
  rm -rf .venv
fi

echo "Creating Python environment..."
$PYTHON -m venv .venv
source .venv/bin/activate

pip install --upgrade pip

echo ""
echo "Installing app packages (may take 5–15 minutes)..."
echo "Do NOT cancel this window — Whisper is large."
echo ""

# Install from requirements.txt only (never use: pip install -e .)
if ! pip install -r requirements.txt; then
  echo ""
  echo "=========================================="
  echo "  SETUP FAILED — see errors above"
  echo "=========================================="
  read -p "Press Enter to close..."
  exit 1
fi

if ! python -c "from app import app; import routes; print('OK')"; then
  echo ""
  echo "=========================================="
  echo "  SETUP FAILED — app could not load"
  echo "=========================================="
  read -p "Press Enter to close..."
  exit 1
fi

echo ""
echo "=========================================="
echo "  Setup complete!"
echo "=========================================="
echo ""
echo "Next: double-click START-APP.command"
read -p "Press Enter to close..."
