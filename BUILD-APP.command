#!/bin/bash
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

APP_NAME="Long Lost Song.app"
STAGING="$ROOT/dist"
APP_DIR="$STAGING/$APP_NAME"
RESOURCES="$APP_DIR/Contents/Resources/app"
ZIP="$STAGING/Long-Lost-Song-mac.zip"

echo "=========================================="
echo "  Building Long Lost Song for sharing"
echo "=========================================="
echo ""
echo "This takes 5–15 minutes (copies Python + speech tools INTO the zip)."
echo "Your friend will NOT need Homebrew or Command Line Tools."
echo ""

if [ ! -d "$ROOT/.venv" ]; then
  echo "ERROR: Setup is not finished on your Mac yet."
  echo "Double-click SETUP-FIRST.command first, then run BUILD-APP.command again."
  read -p "Press Enter to close..."
  exit 1
fi

rm -rf "$STAGING"
mkdir -p "$APP_DIR/Contents/MacOS"
mkdir -p "$RESOURCES"

cp packaging/Info.plist "$APP_DIR/Contents/Info.plist"
cp packaging/app-launcher.sh "$APP_DIR/Contents/MacOS/Long Lost Song"
chmod +x "$APP_DIR/Contents/MacOS/Long Lost Song"

echo "Copying app files..."
rsync -a \
  --exclude '.venv' \
  --exclude 'dist' \
  --exclude 'instance' \
  --exclude '__pycache__' \
  --exclude '.git' \
  --exclude 'Long-Lost-Music 2' \
  --exclude '*.pyc' \
  --exclude '.DS_Store' \
  ./ "$RESOURCES/"

chmod +x "$RESOURCES/packaging/copy-ffmpeg.sh"
bash "$RESOURCES/packaging/copy-ffmpeg.sh" "$RESOURCES/bin"

echo ""
echo "Bundling Python and packages from your working install..."
chmod +x "$RESOURCES/packaging/bundle-local-venv.sh"
bash "$RESOURCES/packaging/bundle-local-venv.sh" "$RESOURCES" "$ROOT"

echo ""
echo "Creating zip (may take a few minutes — file is large)..."
ditto -c -k --sequesterRsrc --keepParent "$APP_DIR" "$ZIP"

echo ""
echo "=========================================="
echo "  Done!"
echo "=========================================="
echo ""
echo "Send: dist/Long-Lost-Song-mac.zip"
echo ""
echo "Friend steps:"
echo "  1. Unzip"
echo "  2. Double-click Long Lost Song.app"
echo "  3. Browser opens — no Homebrew, no setup"
echo ""
echo "Note: Build on the same kind of Mac they use (Apple Silicon vs Intel)."
echo "Email may reject huge attachments — use AirDrop or Google Drive."
echo ""
read -p "Press Enter to close..."
