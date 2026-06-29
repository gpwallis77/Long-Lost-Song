#!/bin/bash
# Launched by Long Lost Song.app — no Homebrew or setup for end users.

APP_ROOT="$(cd "$(dirname "$0")/../Resources/app" && pwd)"
cd "$APP_ROOT" || exit 1

# shellcheck source=/dev/null
source "$APP_ROOT/packaging/runtime-env.sh"

PYTHON="$APP_ROOT/.venv/bin/python"
if [ ! -x "$PYTHON" ]; then
  osascript <<EOF
display dialog "This copy of Long Lost Song is missing its built-in tools.

Download a fresh zip from the person who sent you the app, or ask them to run BUILD-APP.command again." buttons {"OK"} default button "OK" with title "Long Lost Song"
EOF
  exit 1
fi

if [ ! -x "$APP_ROOT/bin/ffmpeg" ]; then
  osascript <<EOF
display dialog "This copy is missing bundled audio tools. Ask for a freshly built zip file." buttons {"OK"} default button "OK" with title "Long Lost Song"
EOF
  exit 1
fi

DEFAULT_PORT=5050
OLD_PIDS=$(lsof -ti :$DEFAULT_PORT 2>/dev/null)
if [ -n "$OLD_PIDS" ]; then
  kill $OLD_PIDS 2>/dev/null || true
  sleep 1
fi

export WHISPER_MODEL=base
export OPEN_BROWSER=1

osascript <<EOF
tell application "Terminal"
  activate
  do script "cd $(printf '%q' "$APP_ROOT") && source packaging/runtime-env.sh && .venv/bin/python main.py"
end tell
EOF
