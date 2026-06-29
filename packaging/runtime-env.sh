# Source this before running the app (bundled tools first).
APP_ROOT="${APP_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
export PATH="$APP_ROOT/bin:$PATH"
