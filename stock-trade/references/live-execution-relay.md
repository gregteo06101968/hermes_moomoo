# Live execution — sending and cancelling real orders through the approval relay

Use when Greg wants an order actually sent ("submit the sell for me", "queue it", "cancel that order"), or asks whether live trading is possible.

## The three paths, never conflated

| Path | Scope | Tooling |
|---|---|---|
| Reads | REAL account | `get_positions`, `get_account_summary`, `get_portfolio_risk`, `real_order_ticket` (dry run) |
| Paper | SIMULATE account | `sim_place_order` / `sim_cancel_order` / `sim_get_orders` / `sim_account` |
| Real orders | REAL account, human-approved | `trade_broker.py` daemon + `submit.py` |

Reads and paper are separate contexts on purpose: flipping paper on must never move the reads. Confirm `total_assets` still matches the real balance after any wiring change.

## Why a broker daemon exists (do not propose a simpler prime)

`unlock_trade` is scoped to a single `OpenSecTradeContext`. The MCP server opens a fresh context per call, so an unlock made anywhere else is already gone by the time the next order is placed. A one-off unlock script therefore buys nothing.

The only options for feeding a password to the server are storing it on disk or passing it per call — both worse than the risk they remove. So: one long-lived process holds the unlocked context, and every order is approved by a human keystroke in that process's terminal.

`trade_broker.py` (in the moomoo MCP server directory):

```
./.venv/bin/python trade_broker.py                    # SIMULATE (default, no password)
./.venv/bin/python trade_broker.py --env real         # REAL, getpass prompt
./.venv/bin/python submit.py --health|--orders|--cancel <id>
./.venv/bin/python submit.py --code SPY --side BUY --qty 1 --price 600
```

`--env` defaults to `simulate`, so live can never happen by omission — it requires typing `real` and then the password. Confirm with `submit.py --health`: `env REAL` + real `acc_id` means live, `SIMULATE` + paper `acc_id` means paper.

## Rules the broker must keep

- **Bind 127.0.0.1 only.** No LAN exposure.
- **Password via `getpass` only** — never stored, never logged, never in chat. Greg types it into the broker's own terminal.
- **Human approval per order**, no auto mode. Anything other than `y`/`yes` rejects; a timeout rejects.
- **Flush buffered stdin before printing the ticket.** Keystrokes typed while idle sit in the buffer and would otherwise approve a ticket Greg never read.
- **Ignore SIGTTOU/SIGTSTP.** A stray Ctrl-Z suspends the process while it still holds the port: connections are accepted and never answered, which looks like a network fault and blocks any second instance from binding.
- Caps: qty ≤ 1000, one order per 5s, warn above ~25% of account. Log every SENT/REJECTED/CANCEL line with a timestamp to an append-only audit file.

## Order sequencing

- Protective leg first, short leg second. If the second leg fails, the residual is a long option, not a naked short.
- The 5s rate guard is real: space independent legs by ~6s or the second is refused with `rate limited`.
- **DAY orders submitted while the market is closed queue to the next open.** Say so before queueing: it converts a decision made at the open into a blind fill nobody is watching.
- Leg risk is the reason live spreads should go out as one combo, not two single orders.

## Combos and the paper limitation

Paper refuses strategies outright: `place_combo_order` returns `-1: "Paper trading does not support option strategy."` A spread can therefore only be rehearsed as two single legs in SIMULATE, and only sent atomically on REAL.

Live combo shape (tuples are rejected — the leg objects are required):

```python
from moomoo import ComboLeg
leg = ComboLeg(); leg.code = "US.SPY261218P695000"; leg.trd_side = TrdSide.SELL; leg.qty_ratio = 1.0
ctx.place_combo_order(combo_leg_list=[leg_short, leg_long], price=<net credit>,
                      qty=1, order_type="NORMAL", trd_env=TrdEnv.REAL, acc_id=acc_id)
```

## Reading and cancelling

- **Reads need no unlock.** `order_list_query` on REAL works from any context — use it to state the live book before acting.
- **Cancelling needs the unlocked context**, i.e. the broker. `modify_order` returns only `order_id`/`trd_env`; never report status from that response — re-read `order_list_query` and quote the `order_status` you actually see (`CANCELLED_ALL`, `WAITING_SUBMIT`, …).
- **A pending ticket is not an order.** It has no id, cannot be cancelled, and only Greg's keystroke can resolve it. Say that plainly instead of implying you can withdraw it.
- `WAITING_SUBMIT` after a close means queued for the next session — not cancelled, not filled.

## Trigger-based position reminders

For "tell me when to take profit", a date-only reminder is weak. Gate a cron job on a script:

- The script prints exactly `none` until a trigger fires, then a `TRIGGER …` block. The cron `monitor` hashes stdout, so identical output skips the agent run entirely.
- **Silence SDK logging in the script** (`logging.disable(logging.CRITICAL)` before importing moomoo). The SDK writes timestamped connection logs to *stdout*, which makes every tick look changed and wakes the agent on every run.
- Cron `script`/`monitor` paths are **bare filenames** resolved under `~/.hermes/scripts/`; absolute paths are refused. Wrap the SDK call in a `.sh` that execs the venv python.
- Choose triggers that mean something: resistance shelves, a % gain on cost, and DTE crossing into the decay window. Pair every trigger watch with a hard one-shot decision date ahead of earnings — a single-contract long option cannot be scaled out, so the choice is all-or-nothing.

## Pitfalls

- `TrdEnv.SIMULATE`/`REAL` are plain strings in this SDK — `.name` raises `AttributeError`.
- `get_acc_list()` returns an empty frame unless called with `filter_trdmarket=TrdMarket.US` and `security_firm`; `accinfo_query` carries no `acc_id` column, so read the id from the account list.
- `acc_id` comes back as numpy `int64` — cast to `int()` or JSON serialisation of the response fails.
- `HTTPServer.server_bind` calls `socket.getfqdn()`, which can stall for a long time on macOS; override `server_bind` and set `server_name` manually for a local daemon.
- `hermes config set` YAML-dumps whatever you pass, so you cannot reliably produce a quoted string env value (`'1'` becomes the literal `'1'`); have the code accept a plain word like `enabled` instead.
- MCP tool lists are fixed at session start and can lag a source edit. Verify new tools with `hermes mcp test <server>`, and drive the broker through its CLI from the current session rather than assuming a just-added tool is visible.
