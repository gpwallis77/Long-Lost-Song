#!/bin/bash
# Downloads a portable Python and creates .venv inside the app bundle (BUILD only).
set -e

DEST="$1"
if [ -z "$DEST" ]; then
  echo "Usage: setup-bundled-python.sh <app-resources-dir>"
  exit 1
fi

ARCH="$(uname -m)"
case "$ARCH" in
  arm64) PBS_ARCH="aarch64-apple-darwin" ;;
  x86_64) PBS_ARCH="x86_64-apple-darwin" ;;
  *)
    echo "ERROR: Unsupported Mac architecture: $ARCH"
    exit 1
    ;;
esac

if ! command -v zstd &>/dev/null; then
  echo "zstd not found — installing via Homebrew (one time)..."
  if ! command -v brew &>/dev/null; then
    echo "ERROR: zstd is required and Homebrew is not installed."
    echo "Install Homebrew from https://brew.sh then run BUILD-APP.command again."
    exit 1
  fi
  brew install zstd
fi

echo "Finding portable Python for $PBS_ARCH..."

# Try GitHub latest release first; fall back to a known-good release if offline/API fails.
PBS_INFO=""
if PBS_INFO="$(python3 - "$PBS_ARCH" <<'PY'
import json
import sys
import urllib.request

arch = sys.argv[1]
suffix = f"{arch}-install_only.tar.zst"
req = urllib.request.Request(
    "https://api.github.com/repos/indygreg/python-build-standalone/releases/latest",
    headers={"User-Agent": "LongLostSong-Build"},
)
with urllib.request.urlopen(req, timeout=60) as resp:
    release = json.load(resp)

tag = release["tag_name"]
for asset in release.get("assets", []):
    name = asset["name"]
    if name.endswith(suffix):
        print(f"{tag}|{name}|{asset['browser_download_url']}")
        break
else:
    sys.exit(1)
PY
)"; then
  :
else
  echo "Using built-in fallback Python release..."
  case "$PBS_ARCH" in
    aarch64-apple-darwin)
      PBS_RELEASE="20250808"
      TARBALL="cpython-3.13.7+20250808-aarch64-apple-darwin-install_only.tar.zst"
      ;;
    x86_64-apple-darwin)
      PBS_RELEASE="20250808"
      TARBALL="cpython-3.13.7+20250808-x86_64-apple-darwin-install_only.tar.zst"
      ;;
  esac
  URL="https://github.com/indygreg/python-build-standalone/releases/download/${PBS_RELEASE}/${TARBALL}"
fi

if [ -n "$PBS_INFO" ]; then
  IFS='|' read -r PBS_RELEASE TARBALL URL <<< "$PBS_INFO"
fi

if [ -z "$URL" ] || [ -z "$TARBALL" ]; then
  echo "ERROR: Could not determine portable Python download for $PBS_ARCH"
  exit 1
fi

STANDALONE="$DEST/.python"
VENV="$DEST/.venv"
CACHE="$DEST/.build-cache"
mkdir -p "$CACHE" "$STANDALONE"

if [ ! -x "$STANDALONE/bin/python3" ]; then
  echo "Downloading portable Python ($PBS_RELEASE)..."
  curl -L --fail -o "$CACHE/$TARBALL" "$URL"
  rm -rf "$STANDALONE"
  mkdir -p "$STANDALONE"
  zstd -d "$CACHE/$TARBALL" --stdout | tar -xf - -C "$STANDALONE" --strip-components=1
  echo "Portable Python ready."
fi

echo "Creating bundled virtual environment..."
rm -rf "$VENV"
"$STANDALONE/bin/python3" -m venv "$VENV"
"$VENV/bin/pip" install --upgrade pip
"$VENV/bin/pip" install -r "$DEST/requirements.txt"
mkdir -p "$DEST/instance"

echo "Bundled Python + packages installed."
