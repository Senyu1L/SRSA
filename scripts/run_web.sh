#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

CERT_PATH="$(python3 - <<'PY'
try:
    import certifi
    print(certifi.where())
except Exception:
    print("")
PY
)"

if [[ -n "$CERT_PATH" ]]; then
  export SSL_CERT_FILE="$CERT_PATH"
  export REQUESTS_CA_BUNDLE="$CERT_PATH"
fi
export PYTHONHTTPSVERIFY=1

PYTHONPATH=src python3 -m srsa.server --host 127.0.0.1 --port 8000
