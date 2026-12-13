#!/usr/bin/env bash
# Moomoo broker terminal launcher (macOS / Linux).
#   ./broker.sh          -> SIMULATE (safe default)
#   ./broker.sh real     -> REAL account (live money)
#
# Defaults to paper on purpose: this file must never arm the live account
# unless "real" is typed explicitly.
set -euo pipefail
cd "$(dirname "$0")"

MODE="sim"
case "${1:-}" in
  ""|sim|--sim)  MODE="sim" ;;
  real|--real)   MODE="real" ;;
  -h|--help|help)
    echo "usage: ./broker.sh [sim|real]"; exit 0 ;;
  *)
    echo "usage: ./broker.sh [sim|real]" >&2; exit 2 ;;
esac

# --- locate a Python that can import moomoo ---------------------------------
pick_python() {
  local c
  for c in \
    "${MOOMOO_PY:-}" \
    "$HOME/.hermes/mcp-servers/moomoo/.venv/bin/python" \
    "./.venv/bin/python" \
    "$(command -v python3 2>/dev/null || true)"
  do
    [ -n "$c" ] && [ -x "$c" ] || continue
    if "$c" -c "import moomoo" >/dev/null 2>&1; then
      echo "$c"; return 0
    fi
  done
  return 1
}

if ! PY="$(pick_python)"; then
  cat >&2 <<'EOF'
ERROR: no Python with the moomoo SDK found.
  Tried: $MOOMOO_PY, ~/.hermes/mcp-servers/moomoo/.venv/bin/python,
         ./.venv/bin/python, python3
  Fix:   python3 -m venv .venv && .venv/bin/pip install moomoo-api
         (or export MOOMOO_PY=/path/to/venv/bin/python)
EOF
  exit 1
fi

# --- OpenD must be listening, or every call hangs ---------------------------
if ! "$PY" - <<'EOF'
import socket, sys
s = socket.socket(); s.settimeout(1.5)
sys.exit(0 if s.connect_ex(("127.0.0.1", 11111)) == 0 else 1)
EOF
then
  echo "ERROR: OpenD is not reachable on 127.0.0.1:11111." >&2
  echo "  Start moomoo_OpenD and wait for it to report ready, then retry." >&2
  exit 1
fi

if [ "$MODE" = "real" ]; then
  cat <<'EOF'
==========================================================
  REAL ACCOUNT - orders will hit live money.
  Unlock trading in the OpenD window before placing orders.
==========================================================
EOF
  exec "$PY" broker.py --real
else
  echo "Starting SIMULATE broker (paper). Use './broker.sh real' for live."
  exec "$PY" broker.py
fi
