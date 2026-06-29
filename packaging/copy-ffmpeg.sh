#!/bin/bash
# Copies ffmpeg/ffprobe into the app bundle during BUILD (developer machine only).
set -e
DEST="$1"
mkdir -p "$DEST"

if command -v ffmpeg &>/dev/null && command -v ffprobe &>/dev/null; then
  cp "$(command -v ffmpeg)" "$DEST/ffmpeg"
  cp "$(command -v ffprobe)" "$DEST/ffprobe"
  chmod +x "$DEST/ffmpeg" "$DEST/ffprobe"
  echo "Bundled ffmpeg from: $(command -v ffmpeg)"
  exit 0
fi

echo "ERROR: ffmpeg not found on your Mac."
echo "Install once on YOUR machine to build the zip for friends:"
echo "  brew install ffmpeg"
echo "Then run BUILD-APP.command again."
exit 1
