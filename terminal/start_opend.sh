#!/usr/bin/env bash
# Start Moomoo OpenD (command-line build) inside a `screen` session so it survives
# a closed terminal / SSH drop. Log in at the prompt yourself; nothing is stored here.
#
#   ./start_opend.sh            start (or re-attach if already running)
#   ./start_opend.sh status     is it up? (process + port 11111)
#   ./start_opend.sh stop       stop OpenD (trade unlock is lost; open orders are unaffected)
#   OPEND_ACCOUNT=12345678 ./start_opend.sh
#                               reuse a remembered login (needs one earlier interactive login)
#
# Detach from the session without stopping OpenD:  Ctrl-A then D
# Login prompts: input_phone_verify_code -code=123456   (SMS code)
set -euo pipefail

# Saved login account (account ID or email only, never a password): ~/hermes/opend.env
# contains a line like   OPEND_ACCOUNT=you@example.com   An OPEND_ACCOUNT given on the
# command line wins over the file.
if [ -z "${OPEND_ACCOUNT:-}" ] && [ -f "$HOME/hermes/opend.env" ]; then
  OPEND_ACCOUNT="$(grep -E '^OPEND_ACCOUNT=' "$HOME/hermes/opend.env" | tail -1 | cut -d= -f2-)"
fi

DIR="$(ls -d "$HOME"/moomoo-opend/moomoo_OpenD_*/moomoo_OpenD_*/ 2>/dev/null | tail -1)"
SESSION="opend"
PORT=11111

port_open() { (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; }
running()   { pgrep -x OpenD >/dev/null 2>&1; }

case "${1:-start}" in
  status)
    if running; then echo "OpenD process: running"; else echo "OpenD process: NOT running"; fi
    if port_open; then echo "port $PORT: open"; else echo "port $PORT: CLOSED"; fi
    screen -ls 2>/dev/null | grep -q "\.$SESSION" && echo "screen session '$SESSION': yes (attach: screen -r $SESSION)" || true
    exit 0 ;;
  stop)
    if screen -ls 2>/dev/null | grep -q "\.$SESSION"; then
      screen -S "$SESSION" -X stuff "exit$(printf '\r')"
      sleep 2
    fi
    pgrep -x OpenD >/dev/null && pkill -x OpenD || true
    echo "stopped"; exit 0 ;;
  start|"") ;;
  *) echo "usage: $0 [start|status|stop]" >&2; exit 2 ;;
esac

[ -n "$DIR" ] && [ -x "$DIR/OpenD" ] || { echo "ERROR: OpenD not found under ~/moomoo-opend" >&2; exit 1; }
command -v screen >/dev/null || { echo "ERROR: install screen (sudo apt install screen)" >&2; exit 1; }

if running; then
  echo "OpenD is already running."
  if screen -ls 2>/dev/null | grep -q "\.$SESSION"; then
    echo "Attaching to its screen session (detach: Ctrl-A then D)..."
    exec screen -r "$SESSION"
  fi
  echo "It was not started by this script, so there is no session to attach to."
  exit 0
fi

ARGS=(-lang=en)
if [ -n "${OPEND_ACCOUNT:-}" ]; then
  ARGS+=("-login_account=$OPEND_ACCOUNT" "-login_by_remember=1")
fi

cd "$DIR"
echo "Starting OpenD in screen session '$SESSION' (detach: Ctrl-A then D)."
echo "Log in at the prompt. Trade unlock is done later by broker.py, not here."
exec screen -S "$SESSION" ./OpenD "${ARGS[@]}"
