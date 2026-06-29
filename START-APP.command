#!/bin/bash
cd "$(dirname "$0")"
APP_ROOT="$(pwd)"
# shellcheck source=/dev/null
source "$APP_ROOT/packaging/runtime-env.sh"

if [ ! -d ".venv" ]; then
  echo "Run SETUP-FIRST.command first."
  read -p "Press Enter to close..."
  exit 1
fi

source .venv/bin/activate

export WHISPER_MODEL=base
export MAX_TRANSCRIBE_SECONDS=90
export MAX_TOTAL_TRANSCRIBE_SECONDS=0
export TRANSCRIPTION_VERSION=4
export MIN_STEM_DURATION_SECONDS=1

if ! python -c "import flask" 2>/dev/null; then
  echo "Flask is not installed. Run SETUP-FIRST.command again."
  read -p "Press Enter to close..."
  exit 1
fi

# If you quit Terminal without closing the app, the old session may still be running.
DEFAULT_PORT=5050
OLD_PIDS=$(lsof -ti :$DEFAULT_PORT 2>/dev/null)
if [ -n "$OLD_PIDS" ]; then
  echo "Closing previous session still using port $DEFAULT_PORT..."
  kill $OLD_PIDS 2>/dev/null || true
  sleep 2
fi

echo "Starting Long Lost Song..."
echo "Your browser will open when the server is ready."
echo "Keep this window open while using the app."
echo ""

python main.py

echo ""
read -p "Press Enter to close..."
