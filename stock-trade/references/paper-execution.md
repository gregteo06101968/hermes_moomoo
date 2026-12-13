# Paper execution — rehearsing a trade before Greg types it live

Use when Greg wants to test an order ("unlock and test", "build simulate", "run this in paper").

## What exists

The Moomoo MCP server exposes four **paper-only** tools when its trading flag is enabled:

- `sim_place_order(code, side, qty, price=None, order_type="LIMIT")`
- `sim_cancel_order(order_id)`
- `sim_get_orders()`
- `sim_account()`

Stock codes take `ORCL` or `US.ORCL`; options need the full OCC code (`US.ORCL270319C170000`).

Account reads (`get_positions`, `get_account_summary`) stay on the **real** account — the read context is governed by `MOOMOO_TRD_ENV` while the order context is a separate hard-coded constant. Turning paper on must never move the reads; verify `total_assets` still matches the real balance after wiring.

## Safe by construction

- The order env is a module constant (`TrdEnv.SIMULATE`), not an env var. No config edit can point it at the real account.
- There is no `unlock_trade()` and no password handling in the server. Never ask for a trading password and never accept one in chat.
- **Real-money placement is not implemented.** Do not tell Greg it is available — a false capability claim is worse than saying no.

## Build / verify sequence

1. **Prove the paper account exists and is funded** before writing a single tool: query account info for `TrdEnv.SIMULATE`. A missing paper account fails quietly into an empty frame.
2. **Prove the round trip with the SDK directly, outside MCP.** Place a resting LIMIT far from market so it cannot fill, list it, cancel it, then re-read the order list to confirm the final status. `modify_order` returns only `order_id`/`trd_env` — never trust its response for status; re-query the list.
3. **Wire the tools**, gate them behind an env flag, and validate inputs: side in BUY/SELL, qty > 0 and capped, LIMIT requires a positive price.
4. **Confirm registration** with `hermes mcp test <server>` — it prints the tool count and every tool name. Do not claim success from the source edit alone.
5. **Exercise each tool once** through the tool interface, including a cancel, and report the resulting status you actually read back.

## Guardrails to keep

- Qty cap (1000) — a free fat-finger check.
- Require a positive price on LIMIT orders.
- Stamp every response with the environment (`env: SIMULATE (paper)`) so a fill can never be confused with a live one.
- Paper fills reset and price differently from the real book; rehearse for sequencing, not for P/L accuracy.

## Rehearsing an exit

Mirror the real order set exactly — same legs, same order types, same limits — so the rehearsal tests the plan rather than a simplification. For a covered-call exit the order is buy-to-close the short call **first**, then sell the shares; reversing it leaves a naked call, which is the mistake this rehearsal exists to catch.
