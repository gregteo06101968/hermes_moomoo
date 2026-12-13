# Moomoo broker terminal

Local command-line broker for Moomoo/OpenD. An analyst agent (Hermes) only
*stages* tickets; nothing is sent until you approve them here.

## Setup
- Moomoo OpenD running on 127.0.0.1:11111, trading unlocked in the OpenD window
  (this terminal never sees or stores your trade password).
- Python venv with the `moomoo-api` SDK in `.venv` (not committed).

## Start
Defaults to SIMULATE — a double-click can never reach the live account.

    broker.bat            (Windows)  SIMULATE
    broker.bat real       (Windows)  REAL account
    ./broker.sh           (mac/linux) SIMULATE
    ./broker.sh real      (mac/linux) REAL account

Both launchers verify a Python that can `import moomoo`, then check that
OpenD is listening on 127.0.0.1:11111 before starting; if either is missing
they explain the fix instead of failing silently.

## Commands
    q SYM / wl / acc / pos / orders     quotes, watchlist, account, positions, today's orders
    exp SYM                             option expiries
    chain SYM YYYY-MM-DD [CALL|PUT]     option chain
    buy|sell SYM QTY LIMIT [stop=P] [gtc=1]
    cancel [ORDER_ID|N|all]             cancel working orders (y/N confirm)
    inbox / approve [ID] / reject [ID]  review staged tickets
    vix 23.25                           set VIX manually (OpenD cannot serve it)

## Staging tickets (agent side)
    python propose.py buy|sell SYM QTY LIMIT [stop=P] [gtc=1] --note "why"
    python propose.py cancel ORDER_ID|all --note "why"
    python propose.py modify ORDER_ID PRICE [QTY] --note "why"

Tickets land in `inbox/` and expire after a TTL. `approve` shows a card and
requires confirmation; every sent order, cancel and modify is appended to `audit.log`.

## Safety rules enforced
- Buys blocked when VIX > 30 or VIX unset.
- Stock buys need `stop=` and risk must fit the per-trade cap (% of assets).
- Sells limited to held quantity (no naked shorts).
- REAL orders need a typed confirmation; the agent never sends orders.

Not financial advice. Use at your own risk.
