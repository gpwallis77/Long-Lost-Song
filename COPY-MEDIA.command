#!/bin/bash
cd "$(dirname "$0")"

mkdir -p static/videos static/images

VIDEO_SRC="$HOME/Downloads/ScreenRecording_06-10-2026 22.mov"
VIDEO_DEST="static/videos/indexing-video.mov"

echo "Long Lost Music — copy indexing video"
echo ""

if [ -f "$VIDEO_SRC" ]; then
  cp "$VIDEO_SRC" "$VIDEO_DEST"
  echo "Copied indexing video to:"
  echo "  $VIDEO_DEST"
else
  echo "Could not find:"
  echo "  $VIDEO_SRC"
  echo ""
  echo "Either:"
  echo "  1. Put the file there and run this again, or"
  echo "  2. Manually copy/rename it to:"
  echo "     $(pwd)/$VIDEO_DEST"
fi

echo ""
read -p "Press Enter to close..."
